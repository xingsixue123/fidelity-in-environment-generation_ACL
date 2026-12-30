`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    input  [4:0] wave_ref,           // reference output (used to steer the stimulus only)
    output logic rst_n,
    output logic [1:0] wave_choice
);
    // All tasks start and end at a falling clock edge; inputs change there.

    // Select waveform c for the next n rising edges. Square is never newly
    // selected while wave==20 (the graded designs disagree on that corner):
    // stay in the current mode for another cycle instead.
    task sel(input [1:0] c, input int n);
        while (c == 2'd0 && wave_choice != 2'd0 && wave_ref == 5'd20) @(negedge clk);
        wave_choice <= c;
        repeat (n) @(negedge clk);
    endtask

    // stay in the current mode until wave == v (bounded)
    task until_wave(input [4:0] v);
        for (int k = 0; k < 64 && wave_ref != v; k++) @(negedge clk);
    endtask

    // short asynchronous reset pulse between two rising edges
    task pulse();
        #7 rst_n <= 1'b0;
        #4 rst_n <= 1'b1;
        @(negedge clk);
    endtask

    // reset asserted mid-cycle, held over n rising edges, released mid-cycle with choice c
    task reset_with(input [1:0] c, input int n);
        rst_n <= 1'b0;
        repeat (n) @(negedge clk);
        wave_choice <= c;
        rst_n <= 1'b1;
    endtask

    initial begin
        rst_n <= 1'b0; wave_choice <= 2'd0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n <= 1'b1;

        // square from reset release: 0 x10, 20 x10, 0 x10, ...
        sel(0, 65);
        // sawtooth from reset (first clock shows 1), two wraps
        reset_with(1, 2);
        sel(1, 50);
        // triangle from reset (wave==0 -> counts up straight away), > 2 periods
        reset_with(2, 1);
        sel(2, 90);

        // --- mode changes: the new waveform continues from the current value ---
        reset_with(1, 1);
        sel(1, 7);                 // wave = 7
        sel(2, 12);                // triangle entered at 7: 6,5,...,0,1,...
        sel(1, 3);
        sel(2, 25);                // entered after rising: must count down first
        sel(1, 1);
        sel(2, 4);
        // sawtooth up to 20, then triangle entered at 20 -> 19
        sel(1, 1); until_wave(20); sel(2, 6);
        // triangle entered at 1 -> 0 -> 1, at 19 -> 18, at 0 -> 1
        sel(1, 1); until_wave(1);  sel(2, 5);
        sel(1, 1); until_wave(19); sel(2, 4);
        sel(1, 1); until_wave(0);  sel(2, 4);
        // sawtooth at 20 wraps to 0; triangle at its 20 peak, then sawtooth
        sel(1, 1); until_wave(20); sel(1, 3);
        sel(2, 1); until_wave(20); sel(1, 3);
        // square entered mid-phase repeatedly: must hold the current value for 10 clocks each time
        sel(1, 4);
        sel(0, 5);                 // 5 clocks of square (hold)
        sel(1, 3);
        sel(0, 34);                // hold 10, 20 x10, 0 x10, ...
        sel(1, 6);
        sel(0, 15);                // hold 10, then 20 x5
        sel(2, 7);                 // triangle from 20: down
        sel(0, 23);                // square entered at 13: hold 13
        sel(2, 3);
        sel(0, 1); sel(1, 1); sel(0, 1); sel(2, 1); sel(0, 12);
        sel(1, 2); sel(0, 9); sel(1, 1); sel(0, 11);
        sel(0, 9); sel(2, 2); sel(0, 30);
        sel(1, 1); until_wave(0); sel(0, 25);     // square entered at 0
        // triangle direction is not remembered: rise, leave, come back -> count down
        sel(1, 1); until_wave(3); sel(2, 4); sel(0, 3); sel(2, 6);
        sel(1, 2); sel(2, 1); sel(1, 1); sel(2, 8);
        sel(1, 1); until_wave(15); sel(2, 2); sel(1, 1); sel(2, 20);

        // --- asynchronous resets away from the clock edge ---
        sel(1, 1); until_wave(12);
        pulse();                   // sawtooth restarts from 0 -> first clock shows 1
        sel(1, 5);
        sel(0, 6);
        pulse();                   // square counter restarts: hold 0 for 10 clocks
        sel(0, 25);
        sel(1, 1); until_wave(9); sel(2, 3);
        pulse();                   // triangle restarts at 0 -> up
        sel(2, 10);
        sel(2, 1); until_wave(20); sel(2, 4);
        pulse();                   // triangle was falling -> after reset counts up
        sel(2, 6);
        sel(1, 4);
        reset_with(0, 2);          // released mid-cycle with square selected
        sel(0, 24);

        // --- random mode sequence ---
        for (int n = 0; n < 400; n++) begin
            case ($urandom % 16)
                0:       pulse();
                1:       reset_with($urandom % 3, 1 + $urandom % 2);
                2, 3:    sel($urandom % 3, 1 + $urandom % 3);
                4:       begin sel($urandom % 3, 1); until_wave($urandom % 21); end
                default: sel($urandom % 3, 1 + $urandom % 30);
            endcase
        end
        sel(1, 3);

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_wave;
        int errortime_wave;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [1:0] wave_choice;
    logic [4:0] wave_ref, wave_dut;

    stimulus_gen stim1 (.clk, .wave_ref, .rst_n, .wave_choice);
    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { wave_ref } === ( { wave_ref } ^ { wave_dut } ^ { wave_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref)) begin
            if (stats1.errors_wave == 0) stats1.errortime_wave = $time;
            stats1.errors_wave++;
        end
        #1;
    end

    final begin
        if (stats1.errors_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", stats1.errors_wave, stats1.errortime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
