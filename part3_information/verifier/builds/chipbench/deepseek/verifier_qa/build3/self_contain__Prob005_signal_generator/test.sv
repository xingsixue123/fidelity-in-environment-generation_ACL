`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    reg [1:0] wave_choice;
    wire [4:0] wave_ref, wave_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (wave_ref !== wave_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; wave_choice = 2'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (25) @(negedge clk);
        @(negedge clk) wave_choice = 2'd1;
        repeat (25) @(negedge clk);
        @(negedge clk) wave_choice = 2'd2;
        repeat (30) @(negedge clk);
        @(negedge clk) wave_choice = 2'd0;
        repeat (25) @(negedge clk);
        @(negedge clk) wave_choice = 2'd2;
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk) wave_choice = (($urandom % 20) == 0) ? $urandom_range(0, 2) : wave_choice;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (30) begin
            @(negedge clk) wave_choice = $urandom_range(0, 2);
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
