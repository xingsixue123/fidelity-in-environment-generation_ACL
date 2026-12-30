`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic rst_n,
    output logic [1:0] wave_choice,
    input wire [4:0] wave
);
    initial begin
        rst_n <= 0; wave_choice <= 0; @(posedge clk); #1 rst_n <= 1;
        repeat (35) @(posedge clk); wave_choice <= 1; repeat (35) @(posedge clk); wave_choice <= 2; repeat (45) @(posedge clk); wave_choice <= 0; repeat (35) @(posedge clk);
        #1;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;
     logic rst_n;
     logic [1:0] wave_choice;
     wire [4:0] wave_ref;
     wire [4:0] wave_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (wave_ref === wave_dut);
    stimulus_gen stim1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice)
    );

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut)
    );

    always @(posedge clk, negedge clk, negedge rst_n) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
