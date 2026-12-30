`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg read_en;
  reg write_en;
  reg [7:0] read_addr;
  reg [7:0] write_addr;
  reg [3:0] write_data;
  wire [3:0] read_data_ref;
  wire [3:0] read_data_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [3:0] ref_vec = {read_data_ref};
  wire [3:0] dut_vec = {read_data_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
    rst_n = 0;
    read_en = 0;
    write_en = 0;
    read_addr = 0;
    write_addr = 0;
    write_data = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    for (i = 0; i < 800; i = i + 1) begin
      if (i > 0 && (i % 300) == 0) begin
        @(negedge clk); rst_n = 0; #1; check; #2; rst_n = 1;
      end
      @(posedge clk);
      read_en <= (($urandom % 3) == 0);
      write_en <= (($urandom % 3) == 0);
      read_addr <= $urandom;
      write_addr <= $urandom;
      write_data <= $urandom;
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
