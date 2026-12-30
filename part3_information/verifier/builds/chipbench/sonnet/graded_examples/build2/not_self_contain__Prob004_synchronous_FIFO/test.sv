`timescale 1ns/1ps
// Testbench for the synchronous FIFO (TopModule vs RefModule).
// - inputs change 1 ns after a posedge (a few cases: reset edges at other offsets); outputs sampled 5x per clock
// - reset: the prompt only says "active low reset" (not async) => reset is always held across >= 1 posedge and
//   outputs are NOT compared between the instant rst_n falls and the first posedge that sees it low
//   (a sync-reset and an async-reset implementation are both accepted).
// - rdata is the registered RAM output: before the first accepted read after a reset it is unspecified
//   (the supplied RAM has no reset) => rdata is compared only after a read was accepted since the last reset;
//   from then on it must hold its value until the next accepted read.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                  // posedges at 5, 15, 25, ...

    reg        rst_n = 1;
    reg        winc  = 0, rinc = 0;
    reg  [7:0] wdata = 0;
    wire       wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    integer errors = 0, samples = 0;
    reg en_cmp = 0;                         // outputs defined (a posedge with reset low has occurred)
    reg rvalid = 0;                         // a read was accepted since the last reset

    always @(posedge clk) if (!rst_n) en_cmp <= 1'b1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) rvalid <= 1'b0;
        else if (rinc && !rempty_r) rvalid <= 1'b1;
    end

    task automatic check(input integer tag);
        reg ok;
        begin
            if (en_cmp) begin
                samples = samples + 1;
                ok = (wfull_r === wfull_d) && (rempty_r === rempty_d) && (!rvalid || (rdata_r === rdata_d));
                if (!ok) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("MISMATCH t=%0t tag=%0d wfull %b/%b rempty %b/%b rdata %h/%h (rvalid=%b)",
                                 $time, tag, wfull_r, wfull_d, rempty_r, rempty_d, rdata_r, rdata_d, rvalid);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        #0.5 check(1);
        #1.0 check(2);
        #1.5 check(3);
        #3.0 check(4);
        #3.0 check(5);
    end

    // ---------------- stimulus helpers ----------------
    // one cycle: set inputs 1 ns after the next posedge (they are sampled at the following posedge)
    task automatic drive(input w, input r, input [7:0] d);
        begin
            @(posedge clk); #1;
            winc = w; rinc = r; wdata = d;
        end
    endtask

    task automatic idle(input integer n);
        integer k;
        for (k = 0; k < n; k = k + 1) drive(0, 0, $urandom);
    endtask

    // random traffic, probabilities in percent
    task automatic rnd(input integer n, input integer pw, input integer pr);
        integer k;
        for (k = 0; k < n; k = k + 1)
            drive((($urandom % 100) < pw), (($urandom % 100) < pr), $urandom);
    endtask

    // assert reset aoff ns after the next posedge, keep it for ncyc posedges, release roff ns after a posedge
    task automatic do_reset(input integer ncyc, input real aoff, input real roff, input integer traffic);
        integer k;
        begin
            @(posedge clk); #(aoff);
            rst_n = 0; en_cmp = 0;
            for (k = 0; k < ncyc; k = k + 1) begin
                @(posedge clk); #1;
                if (traffic == 1) begin winc = $urandom; rinc = $urandom; wdata = $urandom; end
                else if (traffic == 2) begin winc = 1; rinc = 1; wdata = $urandom; end
            end
            #(roff - 1.0);
            rst_n = 1;
        end
    endtask

    task automatic wr_n(input integer n, input [7:0] base);       // n back-to-back writes
        integer k;
        for (k = 0; k < n; k = k + 1) drive(1, 0, base + k * 8'd37);
    endtask
    task automatic rd_n(input integer n);                           // n back-to-back reads
        integer k;
        for (k = 0; k < n; k = k + 1) drive(0, 1, $urandom);
    endtask
    task automatic both_n(input integer n, input [7:0] base);       // n cycles of simultaneous write+read
        integer k;
        for (k = 0; k < n; k = k + 1) drive(1, 1, base + k * 8'd29);
    endtask

    // fill to `level`, stream r+w for n cycles, drain with overshoot
    task automatic steady(input integer level, input integer n, input [7:0] base);
        begin
            wr_n(level, base);
            both_n(n, base ^ 8'h5A);
            rd_n(level + 4);
            idle(2);
        end
    endtask

    integer i, j, k, pw, pr;

    initial begin
        // reset asserted before the first posedge (a genuine falling edge at 1 ns)
        winc = 1; rinc = 1; wdata = 8'h3C;
        #1 rst_n = 0;
        @(posedge clk); @(posedge clk); @(posedge clk); #1;
        wdata = 8'hC3;
        #3 rst_n = 1;

        // ---- 1. empty state, underflow, simultaneous write+read at empty ----
        idle(3);
        for (i = 0; i < 5; i = i + 1) drive(0, 1, 8'hEE);              // underflow reads
        drive(1, 1, 8'hA1);                                            // read blocked at empty, write accepted
        idle(2);
        drive(0, 1, 8'h00);                                            // reads A1
        drive(0, 1, 8'h00);                                            // underflow again
        idle(4);

        // ---- 2. fill to full, overflow writes, full+read simultaneous ----
        wr_n(16, 8'h11);
        for (i = 0; i < 6; i = i + 1) drive(1, 0, 8'hC0 + i);           // overflow attempts
        idle(3);
        drive(1, 1, 8'hD0);                                            // full: write blocked, read accepted
        both_n(20, 8'h60);                                             // steady state one below full
        drive(1, 0, 8'h77); drive(1, 0, 8'h78);                         // refill to full, then blocked
        idle(2);
        rd_n(16);                                                      // drain everything
        rd_n(5);                                                       // underflow reads
        drive(1, 1, 8'h99);                                            // empty: read blocked
        idle(2);
        rd_n(2);
        idle(3);

        // ---- 3. data patterns, pointer wrap-around with many fill levels ----
        wr_n(16, 8'h00); wr_n(2, 8'hFF); rd_n(16); rd_n(2);
        for (j = 1; j <= 33; j = j + 1) begin
            wr_n((j % 17), j * 5);
            if (j % 3 == 0) both_n(j, j);
            rd_n((j % 17) + 1);
            if (j % 5 == 0) idle(1);
        end

        // ---- 4. steady-state simultaneous read+write at many levels ----
        steady(0, 20, 8'h21);
        steady(1, 40, 8'h22);
        steady(2, 40, 8'h23);
        steady(8, 60, 8'h24);
        steady(14, 40, 8'h25);
        steady(15, 40, 8'h26);
        steady(16, 40, 8'h27);

        // ---- 5. reset in directed states ----
        wr_n(16, 8'h31); idle(2);
        do_reset(1, 3.0, 4.0, 0);                                       // full, single-edge reset, between edges
        for (i = 0; i < 4; i = i + 1) drive(0, 1, 8'h00);               // must be empty
        wr_n(3, 8'h41); rd_n(5);
        wr_n(7, 8'h51);
        do_reset(2, 6.5, 2.0, 2);                                       // partial, traffic (w+r) while in reset
        rd_n(2); idle(2);
        wr_n(1, 8'h61); rd_n(2);
        do_reset(3, 1.0, 8.0, 1);                                       // empty, random traffic during reset
        wr_n(16, 8'h71); both_n(5, 8'h72);
        do_reset(1, 8.5, 1.0, 2);                                       // full + simultaneous r/w during reset
        both_n(6, 8'h81); rd_n(8);
        idle(2);

        // ---- 6. random traffic with different read/write rates ----
        rnd(1500, 50, 50);
        rnd(1500, 90, 10);
        rnd(1500, 10, 90);
        rnd(1500, 100, 100);
        rnd(1500, 70, 70);
        rnd(1500, 30, 30);
        rnd(1500, 100, 60);
        rnd(1500, 60, 100);
        rnd(1500, 95, 95);
        rnd(1500, 5, 5);
        rnd(1500, 85, 50);
        rnd(1500, 50, 85);

        // ---- 7. random traffic with mid-run resets in arbitrary states ----
        for (k = 0; k < 120; k = k + 1) begin
            case (k % 6)
                0: begin pw = 90; pr = 20; end
                1: begin pw = 20; pr = 90; end
                2: begin pw = 60; pr = 60; end
                3: begin pw = 100; pr = 100; end
                4: begin pw = 100; pr = 0; end
                default: begin pw = 40; pr = 40; end
            endcase
            rnd(3 + ($urandom % 60), pw, pr);
            do_reset(1 + ($urandom % 3), 1 + ($urandom % 8), 1 + ($urandom % 8), $urandom % 3);
            // after reset: probe underflow, then random traffic
            case ($urandom % 3)
                0: begin rd_n(3); rnd(20 + ($urandom % 40), 60, 40); end
                1: begin rnd(10 + ($urandom % 30), 80, 80); end
                default: begin drive(1, 1, $urandom); rnd(30, 50, 50); end
            endcase
        end
        rnd(3000, 55, 50);
        rnd(3000, 50, 55);
        idle(5);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin #200000000; $display("TIMEOUT"); $finish; end
endmodule
