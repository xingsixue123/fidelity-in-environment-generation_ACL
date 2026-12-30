`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst_n;
  reg  read_en;
  reg  write_en;
  reg [7:0] read_addr;
  reg [7:0] write_addr;
  reg [3:0] write_data;
  wire [3:0] ref_read_data, dut_read_data;
  RefModule ref_u (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(ref_read_data));
  TopModule dut_u (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(dut_read_data));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_read_data !== dut_read_data)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial read_en=0;
  initial write_en=0;
  initial read_addr=0;
  initial write_addr=0;
  initial write_data=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst_n=0;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst_n=1;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      read_en=($urandom%4!=0);
      write_en=($urandom%4!=0);
      read_addr=(i%11==0)?8'hff:(i%8);
      write_addr=(i%13==0)?8'hff:(i%8);
      write_data=$urandom;
      if(i==350) rst_n=0; if(i==353) rst_n=1;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
