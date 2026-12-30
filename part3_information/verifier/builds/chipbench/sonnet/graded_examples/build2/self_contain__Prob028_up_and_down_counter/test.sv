`timescale 1ns/1ps
// Up/down counter testbench: directed mode patterns (all wrap points, mode switched at every count value),
// async reset (glitches between edges, held, mid-count), long random runs.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 1'b1;
    reg mode = 1'b1;
    wire zero_r, zero_d;
    wire [3:0] num_r, num_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_r), .zero(zero_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_d), .zero(zero_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({zero_r, num_r} !== {zero_d, num_d}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d number ref=%0d dut=%0d zero ref=%b dut=%b",
                                          $time, tag, num_r, num_d, zero_r, zero_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic fe; begin @(posedge clk); #1; end endtask
    task automatic cyc(input integer n); begin repeat (n) fe; end endtask
    task automatic drive(input m); begin mode = m; fe; end endtask

    task automatic rst_hold(input integer n);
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

    // wait (following the reference) until number == v is visible
    task automatic wait_num(input integer v);
        begin
            while (num_r != v) fe;
        end
    endtask

    integer i, j, n;
    reg [31:0] r;
    initial begin
        #1 rst_n = 1'b0;
        mode = 1'b1;
        cyc(3); rst_n = 1'b1;
        // count up through several wraps
        cyc(45);
        // count down
        mode = 1'b0; cyc(45);
        // up again
        mode = 1'b1; cyc(25);
        // after reset: counting down first (0 -> 9 wrap)
        rst_hold(2); mode = 1'b0; cyc(25);
        // reset with mode up then down, first edges after reset
        mode = 1'b1; rst_hold(1); cyc(14);
        mode = 1'b0; rst_hold(1); cyc(14);
        // toggle mode every cycle (stays around the start), every 2 cycles, every 3 cycles
        for (i = 0; i < 40; i = i + 1) drive(i[0]);
        for (i = 0; i < 60; i = i + 1) drive(i[1]);
        for (i = 0; i < 90; i = i + 1) drive((i / 3) % 2);
        // switch mode when number == v, for each v and each initial direction; run a few cycles afterwards
        for (i = 0; i < 10; i = i + 1) begin
            for (j = 0; j < 2; j = j + 1) begin
                mode = j[0];
                wait_num(i);
                mode = ~j[0];
                cyc(13);
                mode = j[0];
                wait_num((i + 3) % 10);
                mode = ~j[0]; cyc(1);
                mode = j[0]; cyc(4);
            end
        end
        // up/down oscillation passing through 0 and 9 boundaries
        mode = 1'b1; wait_num(9);
        for (i = 0; i < 12; i = i + 1) begin mode = i[0]; fe; end
        mode = 1'b0; wait_num(0);
        for (i = 0; i < 12; i = i + 1) begin mode = ~i[0]; fe; end
        // reset at every count value / in every mode, glitch and held
        for (i = 0; i < 10; i = i + 1) begin
            for (j = 0; j < 4; j = j + 1) begin
                rst_hold(1);
                mode = j[0];
                wait_num(i);
                mode = j[1];
                case (j)
                    0: rst_glitch;
                    1: rst_hold(1);
                    2: rst_late_glitch;
                    3: rst_hold(2);
                endcase
                cyc(3);
            end
        end
        // random runs with different mode biases and random async resets
        for (n = 0; n < 8; n = n + 1) begin
            for (i = 0; i < 1500; i = i + 1) begin
                r = $urandom;
                case (n % 4)
                    0: mode = r[0];
                    1: mode = (r[1:0] != 0);
                    2: mode = (r[1:0] == 0);
                    3: mode = (r[7:4] < 2) ? ~mode : mode;
                endcase
                if (r[31:20] < 18) begin
                    case (r[19:18])
                        0: rst_glitch;
                        1: rst_hold(1);
                        2: rst_late_glitch;
                        3: rst_hold(2);
                    endcase
                end else fe;
            end
        end
        cyc(30);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
