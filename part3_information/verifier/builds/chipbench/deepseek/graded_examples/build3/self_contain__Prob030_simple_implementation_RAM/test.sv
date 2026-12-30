`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, read_en, write_en;
  reg [7:0] read_addr, write_addr;
  reg [3:0] write_data;
  wire [3:0] ref_data, dut_data;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, a;

  RefModule r(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
              .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(ref_data));
  TopModule d(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
              .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(dut_data));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_data !== dut_data) begin
          if (errors < 10) $display("MISMATCH at %0t: re=%b we=%b ra=%h wa=%h wd=%h ref=%h dut=%h",
                                    $time, read_en, write_en, read_addr, write_addr, write_data, ref_data, dut_data);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    // Every location must have been cleared by reset.
    for (a = 0; a < 8; a = a + 1) begin
      @(posedge clk); read_en <= 1; read_addr <= a[7:0];
    end
    @(posedge clk); read_en <= 0;
    repeat (2) @(posedge clk);
    for (a = 0; a < 8; a = a + 1) begin
      @(posedge clk); write_en <= 1; write_addr <= a[7:0]; write_data <= (a + 1);
      @(posedge clk); write_en <= 0; read_en <= 1; read_addr <= a[7:0];
    end
    @(posedge clk); read_en <= 0;
    repeat (3) @(posedge clk);
    for (i = 0; i < 1000; i = i + 1) begin
      @(posedge clk);
      read_en <= $urandom; write_en <= $urandom;
      read_addr <= $urandom % 8; write_addr <= $urandom % 8; write_data <= $urandom;
    end
    repeat (3) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
