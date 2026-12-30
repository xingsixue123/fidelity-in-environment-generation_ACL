`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [1:0] wave_choice;
    logic [5:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(refv));
    TopModule d(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; wave_choice = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (45) begin @(posedge clk); wave_choice <= 0; end
        repeat (30) begin @(posedge clk); wave_choice <= 1; end
        repeat (70) begin @(posedge clk); wave_choice <= 2; end
        repeat (50) begin @(posedge clk); wave_choice <= 0; end
        repeat (50) begin @(posedge clk); wave_choice <= 1; end
        repeat (50) begin @(posedge clk); wave_choice <= 2; end
        repeat (50) begin @(posedge clk); wave_choice <= 0; end
        repeat (500) begin
            @(posedge clk);
            if (($urandom & 31) == 0) wave_choice <= $urandom % 3;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (300) begin
            @(posedge clk);
            if (($urandom & 15) == 0) wave_choice <= $urandom % 3;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
