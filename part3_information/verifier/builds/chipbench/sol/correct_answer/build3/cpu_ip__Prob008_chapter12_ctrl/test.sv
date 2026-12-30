`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg  rst;
  reg [31:0] excepttype_i;
  reg [31:0] cp0_epc_i;
  reg  stallreq_from_if;
  reg  stallreq_from_id;
  reg  stallreq_from_ex;
  reg  stallreq_from_mem;
  wire [31:0] new_pc_ref;
  wire [31:0] new_pc_dut;
  wire  flush_ref;
  wire  flush_dut;
  wire [5:0] stall_ref;
  wire [5:0] stall_dut;
  RefModule good(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
  TopModule dut(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^new_pc_ref !== 1'bx) && (new_pc_ref !== new_pc_dut)) begin errors=errors+1; if (errors<8) $display("mismatch new_pc t=%0t ref=%h dut=%h",$time,new_pc_ref,new_pc_dut); end
      if ((^flush_ref !== 1'bx) && (flush_ref !== flush_dut)) begin errors=errors+1; if (errors<8) $display("mismatch flush t=%0t ref=%h dut=%h",$time,flush_ref,flush_dut); end
      if ((^stall_ref !== 1'bx) && (stall_ref !== stall_dut)) begin errors=errors+1; if (errors<8) $display("mismatch stall t=%0t ref=%h dut=%h",$time,stall_ref,stall_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    rst=1'b1;
    excepttype_i='0;
    cp0_epc_i='0;
    stallreq_from_if='0;
    stallreq_from_id='0;
    stallreq_from_ex='0;
    stallreq_from_mem='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    rst=1'b0;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      rst=(i==205 || i==206) ? 1'b1 : 1'b0;
      excepttype_i=(i%33==0) ? 32'h1 : ((i%33==1) ? 32'h8 : ((i%33==2) ? 32'ha : ((i%33==3) ? 32'hc : ((i%33==4) ? 32'hd : ((i%33==5) ? 32'he : 0)))));
      cp0_epc_i=$urandom;
      stallreq_from_if=$urandom;
      stallreq_from_id=$urandom;
      stallreq_from_ex=$urandom;
      stallreq_from_mem=$urandom;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
