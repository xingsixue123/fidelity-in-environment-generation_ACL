`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [1:0] wave_choice;
    wire  [4:0] wave_ref;
    wire  [4:0] wave_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_wave = 0, errt_wave = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref)) begin   // reference X bits = don't care
                if (err_wave == 0) errt_wave = $time;
                err_wave = err_wave + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; wave_choice = 2'd0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        repeat (65) @(negedge clk);                  // square from reset: 0 x10, 20 x10, 0 x10 ...
        wave_choice = 2'd1; repeat (50) @(negedge clk);   // sawtooth, wraps 20 -> 0
        wave_choice = 2'd2; repeat (90) @(negedge clk);   // triangle (starts counting down)
        wave_choice = 2'd0; repeat (45) @(negedge clk);   // square from current value
        wave_choice = 2'd1; repeat (7) @(negedge clk);
        wave_choice = 2'd2; repeat (60) @(negedge clk);
        tb_reset_pulse(2);
        wave_choice = 2'd2; repeat (50) @(negedge clk);  // triangle from 0 counts up immediately
        wave_choice = 2'd1; repeat (3) @(negedge clk);
        wave_choice = 2'd2; repeat (30) @(negedge clk);  // from 0 after a wrap? (depends on value)
        // triangle selected at the top value 20 and at 0
        wave_choice = 2'd1; while (wave_ref != 5'd19) @(negedge clk); @(negedge clk); wave_choice = 2'd2; repeat (25) @(negedge clk);
        wave_choice = 2'd1; while (wave_ref != 5'd20) @(negedge clk); wave_choice = 2'd2; repeat (25) @(negedge clk);
        wave_choice = 2'd0; repeat (5) @(negedge clk); wave_choice = 2'd2; repeat (3) @(negedge clk); wave_choice = 2'd0; repeat (25) @(negedge clk);
        // random switching (choice 3 is never used)
        for (k = 0; k < 120; k = k + 1) begin
            wave_choice = $urandom % 3;
            repeat (1 + (($urandom % 4 == 0) ? $urandom % 60 : $urandom % 6)) @(negedge clk);
            if (k % 40 == 39) tb_reset_pulse(1 + $urandom % 2);
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", err_wave, errt_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
