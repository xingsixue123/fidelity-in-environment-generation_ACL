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
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (read_data_ref !== read_data_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
  initial begin
    rst_n = 1'b0;
    read_en = 1'b0;
    write_en = 1'b0;
    read_addr = 8'd0;
    write_addr = 8'd0;
    write_data = 4'd0;
    read_en=0; write_en=0; read_addr=0; write_addr=0; write_data=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk);
      if (i%149==0) rst_n=0;
      else begin
        rst_n=1;
        read_en=$urandom; write_en=$urandom;
        read_addr=$urandom; write_addr=$urandom;
        if (i%5==0) begin read_addr=$urandom_range(0,7); write_addr=$urandom_range(0,7); end
        write_data=$urandom;
      end
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
