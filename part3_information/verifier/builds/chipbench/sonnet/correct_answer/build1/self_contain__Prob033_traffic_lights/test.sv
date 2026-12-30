`timescale 1ns/1ps
// Testbench for the traffic light controller (async active-low reset).
// Clock period 20 (posedge at 10, 30, ...; negedge at 20, 40, ...). Inputs change at the negedge N; reset also at
// P+3 / P+6 / N+8 (between clock edges). Samples per cycle: N+2, N+9, P+1 (+ after mid-cycle reset events).
// Compared: clock[7:0], red, yellow, green at every sample (after the first edge with rst_n low).
// Stimulus: start-up sequence, free run, pass_request pulses at EVERY green-phase clock value (60..1) using the
// reference model's display to time them, held requests, requests in all other phases, resets in every phase
// (sync-to-negedge, asynchronous between edges, pulses, near the edge), then constrained-random.
// Interpretation: pass_request only has an effect while green is shown and clock>10 (clock -> 10); with clock<=10
// the countdown simply continues (a held request must not freeze the counter).
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;

    reg        rst_n, pass_request;
    wire [7:0] r_clock, d_clock;
    wire       r_red, r_yellow, r_green, d_red, d_yellow, d_green;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(r_clock), .red(r_red), .yellow(r_yellow), .green(r_green));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(d_clock), .red(d_red), .yellow(d_yellow), .green(d_green));

    integer errors  = 0;
    integer samples = 0;
    reg armed = 1'b0;

    task automatic chk;
        begin
            if (armed) begin
                samples = samples + 1;
                if ({r_clock, r_red, r_yellow, r_green} !== {d_clock, d_red, d_yellow, d_green}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b pr=%b exp: clock=%0d R=%b Y=%b G=%b | got: clock=%0d R=%b Y=%b G=%b",
                                 $time, rst_n, pass_request, r_clock, r_red, r_yellow, r_green, d_clock, d_red, d_yellow, d_green);
                end
            end
        end
    endtask

    // mid: 0 none; 1 assert rst_n at P+3 (stays low); 2 assert at P+3, release at P+6; 3 release at P+3;
    //      5 release at N+8 (before edge); 6 assert at N+8 (before edge)
    task automatic cyc(input integer mid);
        begin
            #2 chk;
            if (mid == 5)      begin #6 rst_n = 1'b1; #1 chk; end
            else if (mid == 6) begin #6 rst_n = 1'b0; #1 chk; end
            else               begin #7 chk; end
            @(posedge clk);
            #1 chk;
            case (mid)
                1: begin #2 rst_n = 1'b0; #1 chk; end
                2: begin #2 rst_n = 1'b0; #1 chk; #2 rst_n = 1'b1; #1 chk; end
                3: begin #2 rst_n = 1'b1; #1 chk; end
                default: ;
            endcase
            @(negedge clk);
        end
    endtask

    task automatic st(input pr, input rn, input integer mid);
        begin
            pass_request = pr; rst_n = rn;
            cyc(mid);
        end
    endtask

    task automatic run(input integer n, input pr);
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) st(pr, 1'b1, 0);
        end
    endtask

    // run (pass_request=0) until the reference shows green with the given clock value (guarded)
    task automatic wait_green(input integer k);
        integer guard;
        begin
            guard = 0;
            while (!(r_green === 1'b1 && r_clock == k) && guard < 400) begin
                st(1'b0, 1'b1, 0);
                guard = guard + 1;
            end
        end
    endtask
    task automatic wait_red(input integer k);
        integer guard;
        begin
            guard = 0;
            while (!(r_red === 1'b1 && r_clock == k) && guard < 400) begin
                st(1'b0, 1'b1, 0);
                guard = guard + 1;
            end
        end
    endtask
    task automatic wait_yellow(input integer k);
        integer guard;
        begin
            guard = 0;
            while (!(r_yellow === 1'b1 && r_clock == k) && guard < 400) begin
                st(1'b0, 1'b1, 0);
                guard = guard + 1;
            end
        end
    endtask

    integer i, j, k, s;
    integer seed = 32'h33333333;
    reg [31:0] r;

    initial begin
        rst_n = 1'b1; pass_request = 1'b1;
        #3 rst_n = 1'b0;                // real falling edge of rst_n before the first clock edge (t=10)
        @(posedge clk);
        #1 armed = 1'b1;
        @(negedge clk);
        // reset phase (pass_request high must not matter), then start-up sequence and two full periods
        st(1'b1, 1'b0, 0);
        st(1'b0, 1'b0, 0);
        st(1'b1, 1'b0, 0);
        run(170, 1'b0);
        // pass_request pulse at every green clock value 60..1 (one cycle), one value per period
        for (k = 60; k >= 1; k = k - 1) begin
            wait_green(k);
            st(1'b1, 1'b1, 0);
            st(1'b0, 1'b1, 0);
        end
        wait_red(10);
        run(80, 1'b0);
        // pass_request pulse of 2 cycles and held until the end of green, at several start points
        for (k = 60; k >= 2; k = k - 7) begin
            wait_green(k);
            st(1'b1, 1'b1, 0);
            st(1'b1, 1'b1, 0);
            st(1'b0, 1'b1, 0);
            run(30, 1'b0);
            wait_green(k);
            for (i = 0; i < 70; i = i + 1) st(1'b1, 1'b1, 0);     // held through the rest of green, yellow, red...
            run(5, 1'b0);
        end
        // pass_request held for several complete periods, then released at different phases
        run(5, 1'b1);
        run(200, 1'b1);
        run(5, 1'b0);
        for (k = 1; k <= 12; k = k + 1) begin
            wait_green(10 + k);
            run(2, 1'b1);                                         // around the threshold 11, 12, ...
            run(3, 1'b0);
        end
        // requests in red and yellow only (no effect expected)
        for (k = 1; k <= 10; k = k + 1) begin
            wait_red(k);
            st(1'b1, 1'b1, 0);
        end
        for (k = 1; k <= 5; k = k + 1) begin
            wait_yellow(k);
            st(1'b1, 1'b1, 0);
        end
        run(10, 1'b0);
        // request while the last red cycle / first green cycle / first yellow cycle
        wait_red(1);   st(1'b1, 1'b1, 0); st(1'b1, 1'b1, 0); run(3, 1'b0);
        wait_green(1); st(1'b1, 1'b1, 0); st(1'b1, 1'b1, 0); run(3, 1'b0);
        wait_yellow(5);st(1'b1, 1'b1, 0); st(1'b1, 1'b1, 0); run(3, 1'b0);

        // reset in every phase: reset set at the negedge (held 1 or 2 cycles), async assert between edges, pulses
        for (s = 0; s < 90; s = s + 2) begin
            st(1'b0, 1'b0, 0);
            run(s, s[2]);
            case ((s / 2) % 6)
                0: begin st(s[3], 1'b0, 0); st(s[1], 1'b1, 0); end                 // synchronous-to-negedge assert
                1: begin st(s[3], 1'b1, 1); st(1'b0, 1'b0, 0); st(1'b0, 1'b0, 3); end  // assert P+3, release P+3 later
                2: begin st(s[3], 1'b1, 2); st(1'b0, 1'b1, 0); end                 // pulse without an edge
                3: begin st(s[3], 1'b1, 6); st(1'b0, 1'b0, 0); st(1'b0, 1'b0, 5); end  // assert/release near the edge
                4: begin st(s[3], 1'b1, 1); st(1'b1, 1'b0, 0); st(1'b0, 1'b0, 0); st(1'b0, 1'b0, 0); end
                default: begin st(s[3], 1'b0, 0); st(1'b0, 1'b0, 0); st(1'b0, 1'b0, 5); end
            endcase
            run(14, 1'b0);
        end
        // resets right at / around the light changes (use the reference to find them)
        for (k = 0; k < 6; k = k + 1) begin
            case (k)
                0: wait_red(1);
                1: wait_green(1);
                2: wait_yellow(1);
                3: wait_red(10);
                4: wait_green(60);
                default: wait_yellow(5);
            endcase
            st(1'b0, 1'b1, 1);
            st(1'b0, 1'b0, 3);
            run(12, 1'b0);
        end
        // random with occasional resets and pass requests
        for (i = 0; i < 24000; i = i + 1) begin
            r = $random(seed);
            j = 0;
            if (r[31:24] < 8'd3) begin
                case (r[22:20])
                    3'd0: j = 1; 3'd1: j = 2; 3'd2: j = 3; 3'd3: j = 5; 3'd4: j = 6; default: j = 0;
                endcase
            end
            st(((i / 400) % 4 == 0) ? 1'b0 : ((i / 400) % 4 == 1) ? (r[5:0] == 6'd0) : ((i / 400) % 4 == 2) ? (r[2:0] == 3'd0) : r[0],
               !((r[31:24] == 8'd200) || (r[31:24] == 8'd201 && r[7:6] == 2'd0)), j);
        end
        // random bursts of pass_request (held for a few cycles), no reset
        for (i = 0; i < 6000; i = i + 1) begin
            r = $random(seed);
            st(((i / 150) % 3 == 0) ? (r[4:0] == 5'd0) : ((i / 150) % 3 == 1) ? (r[3:0] < 4'd3) : (r[7:0] == 8'd7), 1'b1, 0);
        end
        $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
