`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, read_en, write_en;
    reg [7:0] read_addr, write_addr;
    reg [3:0] write_data;
    wire [3:0] read_data_ref, read_data_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
        .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
        .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (read_data_ref !== read_data_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; read_en = 1'b0; write_en = 1'b0;
        read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        @(negedge clk) begin read_en = 1'b1; write_en = 1'b0; end
        for (i = 0; i < 8; i = i + 1) begin
            @(negedge clk) read_addr = i[7:0];
        end
        @(negedge clk) begin read_en = 1'b0; write_en = 1'b1; end
        for (i = 0; i < 8; i = i + 1) begin
            @(negedge clk);
            write_addr = i[7:0];
            write_data = 4'hA + i[3:0];
        end
        @(negedge clk) begin write_en = 1'b0; read_en = 1'b1; end
        for (i = 0; i < 8; i = i + 1) begin
            @(negedge clk) read_addr = i[7:0];
        end

        @(negedge clk) begin read_en = 1'b0; write_en = 1'b1; write_addr = 8'd1; write_data = 4'h5; end
        @(posedge clk);
        @(negedge clk) begin read_en = 1'b1; write_en = 1'b1; read_addr = 8'd1; write_addr = 8'd1; write_data = 4'h9; end
        @(posedge clk);
        @(negedge clk) begin write_en = 1'b0; end
        @(posedge clk); #1 check;

        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk);
            read_en = $urandom;
            write_en = $urandom;
            read_addr = $urandom_range(0, 7);
            write_addr = $urandom_range(0, 7);
            write_data = $urandom;
        end

        @(negedge clk) begin read_en = 1'b0; write_en = 1'b0; rst_n = 1'b0; end
        #1 check;
        @(negedge clk) begin rst_n = 1'b1; write_en = 1'b1; end
        for (i = 0; i < 8; i = i + 1) begin
            @(negedge clk);
            write_addr = i[7:0];
            write_data = 4'hC - i[3:0];
        end
        @(negedge clk) begin write_en = 1'b0; read_en = 1'b1; end
        for (i = 0; i < 8; i = i + 1) begin
            @(negedge clk) read_addr = i[7:0];
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
