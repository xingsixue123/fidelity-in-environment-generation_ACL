`timescale 1ns/1ps

// Testbench skeleton: clk rising edges at 5,15,...; stimulus applied 1 ns after a rising edge;
// outputs compared at +0.5, +2, +5.5 and +9.5 ns after every rising edge (each = 1 sample).
// vld_out is compared at every sample; lcm_out / mcd_out only while the reference vld_out is 1.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst_n;
    reg  [7:0]  A, B;
    reg         vld_in;
    wire [15:0] lcm_ref, lcm_dut;
    wire [7:0]  mcd_ref, mcd_dut;
    wire        vld_ref, vld_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_ref), .mcd_out(mcd_ref), .vld_out(vld_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_dut), .mcd_out(mcd_dut), .vld_out(vld_dut));

    integer errors = 0, samples = 0, err_lcm = 0, err_mcd = 0, err_vld = 0;
    integer n_done = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(vld_ref, vld_dut, 1)) begin e = 1'b1; err_vld++; end
        if (vld_ref === 1'b1) begin
            if (bad_bits(lcm_ref, lcm_dut, 16)) begin e = 1'b1; err_lcm++; end
            if (bad_bits(mcd_ref, mcd_dut, 8))  begin e = 1'b1; err_mcd++; end
        end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    always @(posedge clk) begin
        #0.5 if (vld_ref === 1'b1) n_done++;
    end

    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    // garbage on the operand buses while vld_in is low
    task automatic scramble;
        A = $urandom; B = $urandom;
    endtask

    // one-cycle request; afterwards the operands change to garbage
    task automatic req(input [7:0] a, input [7:0] b);
        vld_in = 1'b1; A = a; B = b;
        cyc(1);
        vld_in = 1'b0; scramble();
    endtask

    // wait (cycle by cycle, tb-side) until the reference has delivered its result pulse, then leave a gap of idle cycles
    task automatic wait_done(input int gap);
        int guard;
        guard = 0;
        while (vld_ref !== 1'b1 && guard < 600) begin scramble(); cyc(1); guard++; end
        cyc(1);                       // vld_out cycle
        repeat (gap) begin scramble(); cyc(1); end
    endtask

    task automatic request_and_wait(input [7:0] a, input [7:0] b);
        req(a, b);
        wait_done(2 + $urandom_range(0, 3));
    endtask

    // asynchronous reset pulse starting 'off' ns after a rising edge (entered at +1 ns), lasting 'w' ns; realigns to +1 ns
    task automatic rst_pulse(input real off, input real w);
        #(off - 1.0) rst_n = 1'b0;
        #(w) rst_n = 1'b1;
        @(posedge clk); #1;
    endtask

    integer n, i, k, mode;
    reg [7:0] ra, rb, g;
    initial begin
        rst_n = 1'b1; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        #2 rst_n = 1'b0;               // asynchronous assertion before the first clock edge
        cyc(2);
        vld_in = 1'b1; A = 8'd12; B = 8'd18; cyc(2);       // a request while reset is low must be ignored
        vld_in = 1'b0; scramble();
        cyc(1);
        rst_n = 1'b1;
        cyc(30);                       // nothing may happen after the reset release without a request

        // ---- directed pairs (all non-zero), one at a time ----
        request_and_wait(8'd12, 8'd18);
        request_and_wait(8'd18, 8'd12);
        request_and_wait(8'd7,  8'd13);
        request_and_wait(8'd1,  8'd1);
        request_and_wait(8'd5,  8'd5);
        request_and_wait(8'd255, 8'd255);
        request_and_wait(8'd100, 8'd75);
        request_and_wait(8'd64, 8'd48);
        request_and_wait(8'd17, 8'd17);
        request_and_wait(8'd200, 8'd150);
        request_and_wait(8'd3, 8'd255);
        request_and_wait(8'd255, 8'd3);
        request_and_wait(8'd2, 8'd254);
        request_and_wait(8'd254, 8'd2);
        request_and_wait(8'd1, 8'd2);
        request_and_wait(8'd2, 8'd1);
        request_and_wait(8'd97, 8'd89);
        request_and_wait(8'd143, 8'd91);
        request_and_wait(8'd255, 8'd170);
        request_and_wait(8'd16, 8'd240);
        request_and_wait(8'd250, 8'd251);
        request_and_wait(8'd255, 8'd254);
        request_and_wait(8'd128, 8'd1);
        request_and_wait(8'd1, 8'd128);
        request_and_wait(8'd9, 8'd6);
        request_and_wait(8'd15, 8'd10);

        // ---- requests ignored while a short computation is running (only edges L+1 .. L+k are used) ----
        // (12,18): k = 2 subtractions -> a request in the next two cycles is ignored
        for (n = 0; n < 4; n = n + 1) begin
            req(8'd12, 8'd18);
            vld_in = 1'b1; A = 8'd35 + n; B = 8'd21; cyc(1);       // edge L+1
            if (n >= 1) begin A = 8'd9; B = 8'd6; cyc(1); end       // edge L+2
            vld_in = 1'b0; scramble();
            wait_done(3);
        end
        // (255,1)-like long pair with a held request over the first cycles
        req(8'd100, 8'd1);
        vld_in = 1'b1; A = 8'd6; B = 8'd4; cyc(20); vld_in = 1'b0; scramble();
        wait_done(3);

        // ---- reset in the middle of computations and while the result is being delivered ----
        req(8'd200, 8'd3);
        cyc(20);
        rst_pulse(3.0, 1.5);
        cyc(300);                                  // the aborted computation must never produce vld_out
        request_and_wait(8'd30, 8'd45);
        req(8'd12, 8'd18);                         // aborted just before the result edge
        cyc(2);
        rst_pulse(2.0, 3.0);
        cyc(20);
        request_and_wait(8'd21, 8'd14);
        for (n = 0; n < 4; n = n + 1) begin        // reset while vld_out = 1 (result edge is L+4), several offsets
            req(8'd12, 8'd18);
            cyc(4);
            if (vld_ref === 1'b1) begin
                case (n)
                    0: rst_pulse(3.0, 1.0);
                    1: rst_pulse(6.5, 1.0);
                    2: rst_pulse(1.25, 2.0);
                    3: rst_pulse(8.5, 0.75);
                endcase
            end
            cyc(10);
        end
        request_and_wait(8'd48, 8'd36);
        req(8'd6, 8'd4);                           // reset at the load edge+1, different offsets
        rst_pulse(6.0, 1.0);
        cyc(30);
        req(8'd9, 8'd6);
        rst_n = 1'b0; cyc(2); rst_n = 1'b1;        // reset over clock edges
        cyc(30);
        request_and_wait(8'd90, 8'd60);

        // ---- many random requests, one at a time ----
        for (n = 0; n < 260; n = n + 1) begin
            mode = $urandom_range(0, 5);
            case (mode)
                0: begin ra = $urandom_range(1, 255); rb = $urandom_range(1, 255); end
                1: begin ra = $urandom_range(1, 15);  rb = $urandom_range(1, 15);  end
                2: begin g = $urandom_range(1, 16); ra = g * $urandom_range(1, 15); rb = g * $urandom_range(1, 15); end
                3: begin ra = $urandom_range(1, 255); rb = ra; end
                4: begin ra = $urandom_range(1, 255); rb = $urandom_range(1, 4); end
                5: begin ra = $urandom_range(1, 4); rb = $urandom_range(1, 255); end
            endcase
            if (ra == 0) ra = 1;
            if (rb == 0) rb = 1;
            req(ra, rb);
            if ($urandom_range(0, 7) == 0 && ra != rb) begin
                // ignored request somewhere inside the computation window (first 2 edges are always inside)
                vld_in = 1'b1; A = $urandom; B = $urandom; cyc(1);
                vld_in = 1'b0; scramble();
            end
            wait_done(2 + $urandom_range(0, 4));
            if ($urandom_range(0, 40) == 0) begin
                req(8'd77, 8'd33);
                cyc($urandom_range(1, 3));
                rst_pulse(1.5 + $urandom_range(0, 7), 0.5 + $urandom_range(0, 4));
                cyc(20);
            end
        end

        // ---- the long pair: 255/1 needs 254 subtractions; every request that follows (zero operands included)
        //      arrives while it is running and must be ignored; the result is then checked ----
        req(8'd255, 8'd1);
        cyc(4);
        req(8'd0, 8'd5);
        cyc(2);
        req(8'd5, 8'd0);
        cyc(7);
        req(8'd0, 8'd0);
        cyc(15);
        vld_in = 1'b1; A = 8'd10; B = 8'd15; cyc(30); vld_in = 1'b0; scramble();   // request held high for 30 cycles
        cyc(40);
        for (i = 0; i < 40; i = i + 1) begin
            vld_in = ($urandom_range(0, 2) == 0); A = $urandom; B = $urandom; cyc(3);
        end
        vld_in = 1'b0; scramble();
        cyc(20);
        req(8'd7, 8'd7);                           // still busy (about 240 edges after the load, the result edge is 256)
        cyc(20);
        wait_done(6);
        // after the long pair finished the unit is idle again and serves a normal request
        request_and_wait(8'd36, 8'd24);
        request_and_wait(8'd255, 8'd1);
        request_and_wait(8'd8, 8'd12);
        cyc(20);
        $finish;
    end

    final begin
        if (err_vld) $display("Hint: Output 'vld_out' has %0d mismatching samples.", err_vld);
        else         $display("Hint: Output 'vld_out' has no mismatches.");
        if (err_lcm) $display("Hint: Output 'lcm_out' has %0d mismatching samples.", err_lcm);
        else         $display("Hint: Output 'lcm_out' has no mismatches.");
        if (err_mcd) $display("Hint: Output 'mcd_out' has %0d mismatching samples.", err_mcd);
        else         $display("Hint: Output 'mcd_out' has no mismatches.");
        $display("Hint: %0d result pulses seen from the reference.", n_done);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
