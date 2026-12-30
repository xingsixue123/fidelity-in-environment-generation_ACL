`timescale 1ns/1ps
// Settable counter testbench: directed set/zero/wrap tests, set at all counter phases, async reset (also glitches between
// clock edges and with set active), random runs.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg rst_n = 1'b1;
    reg set = 1'b0;
    reg [3:0] set_num = 4'd0;
    wire zero_r, zero_d;
    wire [3:0] num_r, num_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_r), .number(num_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_d), .number(num_d));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({zero_r, num_r} !== {zero_d, num_d}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d zero ref=%b dut=%b number ref=%h dut=%h",
                                          $time, tag, zero_r, zero_d, num_r, num_d);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    task automatic fe; begin @(posedge clk); #1; end endtask
    task automatic cyc(input integer n); begin repeat (n) fe; end endtask

    // drive inputs for one cycle (applied 1 ns after a posedge, sampled at the next one)
    task automatic drive(input s, input [3:0] v);
        begin set = s; set_num = v; fe; end
    endtask

    // async reset asserted 2 ns after a posedge, held for n edges, released 1 ns after a posedge
    task automatic rst_hold(input integer n);
        begin
            #1 rst_n = 1'b0;
            #0.5 check(10);
            repeat (n) fe;
            rst_n = 1'b1;
            #0.5 check(11);
        end
    endtask
    // glitch between clock edges (no posedge while low)
    task automatic rst_glitch;
        begin
            #1 rst_n = 1'b0;
            #0.4 check(12);
            #1.5 rst_n = 1'b1;
            #0.4 check(13);
        end
    endtask
    // reset spanning the falling clock edge but no rising edge: low at +6.0 .. +8.0 (between negedge and next posedge)
    task automatic rst_late_glitch;
        begin
            #5 rst_n = 1'b0;
            #0.4 check(14);
            #1.6 rst_n = 1'b1;
            #0.4 check(15);
        end
    endtask

    integer i, j, k, n, pr;
    reg [31:0] r;
    initial begin
        #1 rst_n = 1'b0;
        set = 0; set_num = 4'd0;
        cyc(3); rst_n = 1'b1;
        // free running, several wraps (set inactive)
        cyc(40);
        // single-cycle set of every value after every possible count phase
        for (i = 0; i < 16; i = i + 1) begin
            for (j = 0; j < 16; j = j + 1) begin
                cyc((i + 3 * j) % 16);                 // different count phases
                drive(1'b1, j[3:0]);
                drive(1'b0, (j + 5) & 4'hF);            // set_num changes but set low -> ignored
                cyc(1 + (i % 3));
            end
        end
        // set on the very first edge after reset release
        rst_hold(2);
        drive(1, 4'd9); drive(0, 4'd0); cyc(20);
        rst_hold(1);
        drive(1, 4'd0); drive(0, 4'd7); cyc(20);
        // set to 0 repeatedly and set to 15, set held for several cycles with constant / changing set_num
        drive(1, 4'd0); drive(1, 4'd0); drive(1, 4'd0); drive(0, 4'd3); cyc(20);
        drive(1, 4'd15); drive(1, 4'd15); drive(0, 4'd0); cyc(20);
        for (i = 0; i < 40; i = i + 1) drive(1, i[3:0] * 4'd7 + 4'd3);
        drive(0, 4'd0); cyc(20);
        // set toggling each cycle
        for (i = 0; i < 40; i = i + 1) drive(i[0], (i * 5 + 2) & 4'hF);
        cyc(20);
        // set pulses spaced so the set value is just about to wrap (15->0)
        for (i = 0; i < 16; i = i + 1) begin
            drive(1, 4'd14); drive(0, 4'd1); cyc(i);
        end
        cyc(20);
        // asynchronous reset tests: glitches between edges, resets with set active, resets at every counter phase
        for (i = 0; i < 20; i = i + 1) begin
            cyc(i);
            set = (i % 2); set_num = i[3:0] + 4'd1;
            case (i % 4)
                0: rst_glitch;
                1: rst_hold(1);
                2: rst_late_glitch;
                3: rst_hold(2 + (i % 3));
            endcase
            cyc(i % 5);
            set = 0;
            cyc(18);
        end
        // reset held while set toggles and set_num changes (reset must dominate), release with set active
        #1 rst_n = 1'b0; #0.5 check(16);
        for (i = 0; i < 6; i = i + 1) begin set = i[0]; set_num = 4'hA + i[3:0]; fe; end
        set = 1; set_num = 4'd4; rst_n = 1'b1; #0.5 check(17);
        fe; set = 0; cyc(30);
        // random runs with several set densities and random async resets
        for (n = 0; n < 8; n = n + 1) begin
            for (i = 0; i < 1500; i = i + 1) begin
                r = $urandom;
                case (n % 4)
                    0: set = (r[1:0] == 0);
                    1: set = r[0];
                    2: set = (r[2:0] == 0);
                    3: set = (r[3:0] != 0);
                endcase
                set_num = (r[11:8] < 3) ? 4'd0 : r[7:4];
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
        set = 0; cyc(40);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
