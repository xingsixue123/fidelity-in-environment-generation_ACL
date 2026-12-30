`timescale 1ns/1ps
// Traffic light testbench. pass_request is driven relative to the reference's current phase/countdown so that every
// (phase, clock value) combination is hit, plus long random runs and asynchronous resets at all phases.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 1'b1;
    reg pass_request = 1'b0;
    wire [7:0] clk_r, clk_d;
    wire red_r, yel_r, grn_r, red_d, yel_d, grn_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clk_r), .red(red_r), .yellow(yel_r), .green(grn_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clk_d), .red(red_d), .yellow(yel_d), .green(grn_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({clk_r, red_r, yel_r, grn_r} !== {clk_d, red_d, yel_d, grn_d}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d clock ref=%0d dut=%0d rgy ref=%b%b%b dut=%b%b%b",
                                          $time, tag, clk_r, clk_d, red_r, grn_r, yel_r, red_d, grn_d, yel_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic fe; begin @(posedge clk); #1; end endtask
    task automatic cyc(input integer n); begin repeat (n) fe; end endtask

    // phase of the reference: 0 red, 1 green, 2 yellow, 3 all off
    function integer ph_r(input integer dummy);
        begin ph_r = red_r ? 0 : grn_r ? 1 : yel_r ? 2 : 3; end
    endfunction
    // wait (following the reference) until phase ph shows countdown value t
    task automatic wait_state(input integer ph, input integer t);
        begin
            while (!(ph_r(0) == ph && clk_r == t)) fe;
        end
    endtask
    task automatic pulse(input integer w);
        begin pass_request = 1'b1; cyc(w); pass_request = 1'b0; end
    endtask

    task automatic rst_hold(input integer n);       // assert 2 ns after posedge, release 1 ns after the n-th posedge
        begin
            #1 rst_n = 1'b0;
            #0.5 check(10);
            repeat (n) fe;
            rst_n = 1'b1;
            #0.5 check(11);
        end
    endtask
    task automatic rst_glitch;
        begin
            #1 rst_n = 1'b0;
            #0.4 check(12);
            #1.5 rst_n = 1'b1;
            #0.4 check(13);
        end
    endtask
    task automatic rst_late_glitch;
        begin
            #5 rst_n = 1'b0;
            #0.4 check(14);
            #1.6 rst_n = 1'b1;
            #0.4 check(15);
        end
    endtask
    // reset variants
    task automatic rst_var(input integer v);
        begin
            case (v % 6)
                0: rst_glitch;
                1: rst_hold(1);
                2: rst_late_glitch;
                3: rst_hold(2);
                4: rst_hold(3 + (v % 4));
                5: begin #1 rst_n = 1'b0; #0.5 check(18); fe; fe; #5 rst_n = 1'b1; #0.5 check(19); end
            endcase
        end
    endtask

    integer i, j, k, ph, n, dens;
    reg [31:0] r;
    initial begin
        #1 rst_n = 1'b0;
        pass_request = 1'b1;                       // pass_request while in reset: ignored
        cyc(3);
        pass_request = 1'b0;
        rst_n = 1'b1;
        // ---- 3 full cycles, no requests
        cyc(3 * 75 + 7);
        // ---- single-cycle request at each (phase, countdown)
        for (ph = 0; ph < 3; ph = ph + 1) begin
            for (k = (ph == 0 ? 10 : ph == 1 ? 60 : 5); k >= 1; k = k - 1) begin
                wait_state(ph, k);
                pulse(1);
            end
        end
        // ---- request held for w cycles at (green, t), for the interesting boundary region, w = 2, 3, 12
        for (k = 16; k >= 6; k = k - 1) begin wait_state(1, k); pulse(2); end
        for (k = 13; k >= 1; k = k - 1) begin wait_state(1, k); pulse(3); end
        for (k = 12; k >= 8; k = k - 1) begin wait_state(1, k); pulse(12); end
        // ---- request starting in red / yellow, extending into the next phase
        for (k = 10; k >= 1; k = k - 1) begin wait_state(0, k); pulse(k + 1 + (k % 3)); end
        for (k = 5; k >= 1; k = k - 1)  begin wait_state(2, k); pulse(k + 1 + (k % 3)); end
        for (k = 5; k >= 1; k = k - 1)  begin wait_state(2, k); pulse(k + 62); end
        // ---- request held continuously for several full cycles
        wait_state(0, 10);
        pass_request = 1'b1; cyc(4 * 75); pass_request = 1'b0;
        cyc(80);
        // ---- request just after green start / around the end of green, two requests in the same green phase
        for (k = 60; k >= 52; k = k - 1) begin
            wait_state(1, k); pulse(1); cyc(3); pulse(1); cyc(1); pulse(2);
        end
        for (k = 20; k >= 1; k = k - 1) begin
            wait_state(1, 60); cyc(60 - 20 + (20 - k)); pulse(1); cyc(2); pulse(1);
        end
        // ---- request every other cycle / every third cycle for several cycles
        for (i = 0; i < 400; i = i + 1) begin pass_request = i[0]; fe; end
        for (i = 0; i < 400; i = i + 1) begin pass_request = (i % 3 == 0); fe; end
        pass_request = 1'b0; cyc(80);
        // ---- asynchronous resets at many phases (and during start-up), with pass_request active in some
        for (n = 0; n < 150; n = n + 1) begin
            // start-up phase resets (n % 7 == 0): reset again 0..3 edges after release
            if (n % 7 == 0) begin
                rst_hold(1 + (n % 3));
                cyc(n % 4);
                pass_request = n[0];
                rst_var(n);
                pass_request = 1'b0;
            end else begin
                ph = (n % 3);
                k  = (ph == 0) ? 1 + (n % 10) : (ph == 1) ? 1 + ((n * 7) % 60) : 1 + (n % 5);
                wait_state(ph, k);
                pass_request = (n % 5 == 0);
                rst_var(n);
                pass_request = 1'b0;
            end
            cyc(10 + (n % 6) * 12);               // runs through red, sometimes well into green
            if (n % 4 == 1) begin pulse(1); cyc(5); end
        end
        // ---- random pass_request densities over many cycles, with rare random resets
        for (dens = 0; dens < 8; dens = dens + 1) begin
            for (i = 0; i < 1500; i = i + 1) begin
                r = $urandom;
                case (dens % 4)
                    0: pass_request = (r[7:0] < 2);
                    1: pass_request = (r[7:0] < 12);
                    2: pass_request = (r[7:0] < 64);
                    3: pass_request = r[0];
                endcase
                if (dens >= 4 && r[31:20] < 6) begin
                    rst_var(r[19:16]);
                end else fe;
            end
        end
        pass_request = 1'b0;
        cyc(200);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
