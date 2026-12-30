`timescale 1 ps/1 ps
`define OK 12
`define INCORRECT 13

module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [1:0] wave_choice
);

    task automatic run(input logic [1:0] ch, input int n);
        repeat (n) begin @(posedge clk); wave_choice <= ch; end
    endtask

    initial begin

        rst_n <= 1'b0; wave_choice <= 2'd0;
        repeat (3) @(posedge clk);
        #2 rst_n = 1'b1;
        run(0, 65);          // square from reset release
        run(1, 50);          // sawtooth from the current value
        run(2, 70);          // triangle: count down first
        run(1, 13);
        run(0, 45);          // square from a mid value
        run(2, 47);
        run(0, 15);          // square while high / low
        run(2, 30);
        run(1, 30);
        run(2, 25);
        run(0, 3);           // short square stint restarts its count
        run(1, 2);
        run(0, 25);
        run(2, 1);
        run(0, 12);
        run(1, 21);
        run(2, 41);
        repeat (60) run($urandom % 3, 1 + $urandom % 45);
        run(2, 7);
        #2 rst_n = 1'b0;     // asynchronous reset mid-run
        run(2, 3);
        #2 rst_n = 1'b1;
        run(2, 30);
        run(0, 25);
        #2 rst_n = 1'b0;
        run(0, 2);
        #2 rst_n = 1'b1;
        run(0, 45);
        run(1, 30);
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

    reg clk=0;
    initial forever
        #5 clk = ~clk;

    logic rst_n;
    logic [1:0] wave_choice;
    logic [4:0] wave_ref;
    logic [4:0] wave_dut;

    wire match_wave = (wave_ref === (wave_ref ^ wave_dut ^ wave_ref));
    wire tb_match = match_wave;
    wire tb_mismatch = ~tb_match;

    stimulus_gen stim1 (
        .clk(clk),
        .rst_n,
        .wave_choice );

    RefModule good1 (
        .clk,
        .rst_n,
        .wave_choice,
        .wave(wave_ref) );

    TopModule top_module1 (
        .clk,
        .rst_n,
        .wave_choice,
        .wave(wave_dut) );

    // Compare all outputs 1 ps before every rising and every falling edge of clk.
    reg sample_tick = 0;
    initial begin
        #4;
        forever begin
            sample_tick = ~sample_tick;
            #5;
        end
    end

    always @(sample_tick) begin
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (!match_wave) begin
            if (stats1.errors_wave == 0) stats1.errortime_wave = $time;
            stats1.errors_wave = stats1.errors_wave + 1'b1;
        end
    end

    final begin
        if (stats1.errors_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", stats1.errors_wave, stats1.errortime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    // add timeout
    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
