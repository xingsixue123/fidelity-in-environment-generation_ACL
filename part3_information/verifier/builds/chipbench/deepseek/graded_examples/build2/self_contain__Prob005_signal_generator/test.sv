`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic [1:0] wave_choice
);
    integer i;
    initial begin
        rst_n = 0; wave_choice = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // Exercise waveform changes without reset so the generator must continue.
        repeat (25) @(posedge clk);
        wave_choice <= 2'd1;
        repeat (30) @(posedge clk);
        wave_choice <= 2'd2;
        repeat (45) @(posedge clk);
        wave_choice <= 2'd0;
        repeat (35) @(posedge clk);
        wave_choice <= 2'd2;
        repeat (45) @(posedge clk);
        wave_choice <= 2'd1;
        repeat (30) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n;
    logic [1:0] wave_choice;
    logic [4:0] ref_wave, dut_wave;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice));
    RefModule r(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(ref_wave));
    TopModule d(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(dut_wave));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_wave !== dut_wave) errors = errors + 1;
        if (rst_n === 1'b0 && dut_wave !== 5'd0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
