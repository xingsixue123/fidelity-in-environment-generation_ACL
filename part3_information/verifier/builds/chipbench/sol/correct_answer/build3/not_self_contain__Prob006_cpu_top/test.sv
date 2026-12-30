`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  inputReady;
  reg  reset_n;
  wire  readM_ref;
  wire  readM_dut;
  wire [15:0] address_ref;
  wire [15:0] address_dut;
  wire [15:0] num_inst_ref;
  wire [15:0] num_inst_dut;
  wire [15:0] output_port_ref;
  wire [15:0] output_port_dut;
  tri [15:0] data_ref, data_dut;
  function [15:0] rom(input [15:0] addr);
    case(addr)
      0: rom=16'h4005; 1: rom=16'h4103; 2: rom=16'hf180;
      3: rom=16'hf81c; 4: rom=16'h8220; 5: rom=16'h7320;
      6: rom=16'hfc1c; 7: rom=16'h0102; 8: rom=16'h4263;
      9: rom=16'ha00b; 10: rom=16'hf01d; 11: rom=16'hfc1c;
      12: rom=16'hf01d; default: rom=16'hf01d;
    endcase
  endfunction
  reg [15:0] stored_ref=0, stored_dut=0;
  assign data_ref = readM_ref ? (address_ref==16'd37 ? stored_ref : rom(address_ref)) : 16'bz;
  assign data_dut = readM_dut ? (address_dut==16'd37 ? stored_dut : rom(address_dut)) : 16'bz;
  always @(posedge clk) begin
    if (!readM_ref && address_ref==16'd37 && data_ref!==16'bz) stored_ref<=data_ref;
    if (!readM_dut && address_dut==16'd37 && data_dut!==16'bz) stored_dut<=data_dut;
  end
  RefModule good(.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
  TopModule dut(.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady), .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^readM_ref !== 1'bx) && (readM_ref !== readM_dut)) begin errors=errors+1; if (errors<8) $display("mismatch readM t=%0t ref=%h dut=%h",$time,readM_ref,readM_dut); end
      if ((^address_ref !== 1'bx) && (address_ref !== address_dut)) begin errors=errors+1; if (errors<8) $display("mismatch address t=%0t ref=%h dut=%h",$time,address_ref,address_dut); end
      if ((^num_inst_ref !== 1'bx) && (num_inst_ref !== num_inst_dut)) begin errors=errors+1; if (errors<8) $display("mismatch num_inst t=%0t ref=%h dut=%h",$time,num_inst_ref,num_inst_dut); end
      if (output_port_ref !== output_port_dut) begin errors=errors+1; if (errors<8) $display("mismatch output_port t=%0t ref=%h dut=%h",$time,output_port_ref,output_port_dut); end
      if (data_ref !== data_dut) begin errors=errors+1; if(errors<8) $display("mismatch data bus t=%0t ref=%h dut=%h",$time,data_ref,data_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    inputReady='0;
    reset_n=1'b0;
    repeat(3) @(negedge clk);
    #1; check();
    reset_n=1'b1;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      inputReady=((i%17)<14);
      reset_n=(i==205 || i==206) ? 1'b0 : 1'b1;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
