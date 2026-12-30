`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, data, data_valid;
    wire match_ref, match_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (match_ref !== match_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; data = 1'b0; data_valid = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        @(negedge clk) begin data_valid = 1; data = 1; end
        @(negedge clk) data = 0;
        @(negedge clk) data = 1;
        @(negedge clk) data = 1;
        @(negedge clk) data = 0;
        @(negedge clk) data_valid = 1;
        @(negedge clk) data = 0;
        @(negedge clk) data = 1;
        @(negedge clk) data = 1;
        @(negedge clk) data = 0;
        for (i = 0; i < 900; i = i + 1) begin
            @(negedge clk);
            data_valid = $urandom;
            data = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (20) begin
            @(negedge clk);
            data_valid = $urandom;
            data = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
