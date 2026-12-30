`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, read_en, write_en,
    output logic [7:0] read_addr, write_addr,
    output logic [3:0] write_data
);
    integer i;
    initial begin
        rst_n = 0; read_en = 0; write_en = 0;
        read_addr = 0; write_addr = 0; write_data = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        // Check that all entries reset to zero, including odd indices.
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk); read_en <= 1; read_addr <= i;
        end
        @(posedge clk); read_en <= 0;
        repeat (2000) @(posedge clk) begin
            read_en   <= $urandom;
            write_en  <= $urandom;
            read_addr <= $urandom_range(0, 7);
            write_addr <= $urandom_range(0, 7);
            write_data <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;
    logic [3:0] ref_d, dut_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                      .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data));
    RefModule r(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(ref_d));
    TopModule d(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(dut_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_d !== dut_d) errors = errors + 1;
        if (rst_n === 1'b0 && dut_d !== 4'b0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
