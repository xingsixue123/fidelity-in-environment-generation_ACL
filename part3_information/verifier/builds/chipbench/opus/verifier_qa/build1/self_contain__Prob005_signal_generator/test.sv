`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_wave = 0;
    int errortime_wave = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [1:0] wave_choice;
    logic [4:0] wave_ref;
    logic [4:0] wave_dut;

    task automatic mode(input logic [1:0] m, input int n);
        @(posedge clk) wave_choice <= m;
        repeat (n - 1) @(posedge clk);
    endtask
    // switch to m right after the reference shows value v (or after maxwait cycles)
    task automatic mode_at(input logic [1:0] m, input logic [4:0] v, input int n);
        int k;
        k = 0;
        while (wave_ref !== v && k < 60) begin @(posedge clk); k++; end
        mode(m, n);
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut) );

    wire tb_match = (wave_ref === (wave_ref ^ wave_dut ^ wave_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(wave_ref === (wave_ref ^ wave_dut ^ wave_ref))) begin
            if (errors_wave == 0) errortime_wave = $time;
            errors_wave++;
        end
    end

    initial begin
        rst_n <= 1'b0; wave_choice <= 2'd0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;                     // square selected at reset release
        repeat (65) @(posedge clk);
        mode(2'd1, 50);                      // sawtooth through the wrap 20 -> 0
        mode(2'd2, 60);                      // triangle from the current value
        mode_at(2'd0, 5'd13, 45);            // square from 13
        mode_at(2'd2, 5'd20, 50);            // triangle from 20
        mode_at(2'd2, 5'd0, 1);
        mode(2'd1, 7);
        mode(2'd2, 30);
        mode_at(2'd1, 5'd4, 30);
        mode_at(2'd0, 5'd0, 35);             // square from 0
        mode(2'd2, 3);
        mode(2'd0, 12);                      // square interrupted before the first switch
        mode(2'd1, 2);
        mode(2'd0, 25);
        // asynchronous reset while the square wave is high
        mode_at(2'd0, 5'd20, 3);
        #3 rst_n = 1'b0;
        repeat (2) @(posedge clk);
        #3 rst_n = 1'b1;
        repeat (30) @(posedge clk);
        #3 rst_n = 1'b0;
        @(posedge clk) wave_choice <= 2'd2;
        #3 rst_n = 1'b1;                     // triangle selected at reset release: counts up from 0
        repeat (50) @(posedge clk);
        #3 rst_n = 1'b0;
        @(posedge clk) wave_choice <= 2'd1;
        #3 rst_n = 1'b1;
        repeat (25) @(posedge clk);
        repeat (60) mode($urandom % 3, 1 + $urandom % 45);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", errors_wave, errortime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
