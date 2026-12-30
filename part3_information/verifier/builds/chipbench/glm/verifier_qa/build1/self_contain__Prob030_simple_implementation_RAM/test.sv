`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n,read_en,write_en; reg [7:0] read_addr,write_addr; reg [3:0] write_data;
  logic [3:0] rd_ref,rd_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.read_en,.write_en,.read_addr,.write_addr,.write_data,.read_data(rd_ref));
  TopModule dut(.clk,.rst_n,.read_en,.write_en,.read_addr,.write_addr,.write_data,.read_data(rd_dut));
  always @(posedge clk) begin #1; samples++; if(rd_dut!==rd_ref) errors++; end
  initial begin
    rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;#3;samples++;if(rd_dut!==rd_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<1000;i++) begin
      @(negedge clk);
      read_en=$urandom&1;write_en=$urandom&1;read_addr=$urandom&7;write_addr=$urandom&7;write_data=$urandom&15;
    end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
