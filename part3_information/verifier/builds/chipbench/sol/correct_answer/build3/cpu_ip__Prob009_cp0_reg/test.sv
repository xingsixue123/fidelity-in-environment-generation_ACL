`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst;
  reg  we_i;
  reg [4:0] waddr_i;
  reg [4:0] raddr_i;
  reg [31:0] data_i;
  reg [31:0] excepttype_i;
  reg [5:0] int_i;
  reg [31:0] current_inst_addr_i;
  reg  is_in_delayslot_i;
  wire [31:0] data_o_ref;
  wire [31:0] data_o_dut;
  wire [31:0] count_o_ref;
  wire [31:0] count_o_dut;
  wire [31:0] compare_o_ref;
  wire [31:0] compare_o_dut;
  wire [31:0] status_o_ref;
  wire [31:0] status_o_dut;
  wire [31:0] cause_o_ref;
  wire [31:0] cause_o_dut;
  wire [31:0] epc_o_ref;
  wire [31:0] epc_o_dut;
  wire [31:0] config_o_ref;
  wire [31:0] config_o_dut;
  wire [31:0] prid_o_ref;
  wire [31:0] prid_o_dut;
  wire  timer_int_o_ref;
  wire  timer_int_o_dut;
  RefModule good(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
  TopModule dut(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^data_o_ref !== 1'bx) && (data_o_ref !== data_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch data_o t=%0t ref=%h dut=%h",$time,data_o_ref,data_o_dut); end
      if ((^count_o_ref !== 1'bx) && (count_o_ref !== count_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch count_o t=%0t ref=%h dut=%h",$time,count_o_ref,count_o_dut); end
      if ((^compare_o_ref !== 1'bx) && (compare_o_ref !== compare_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch compare_o t=%0t ref=%h dut=%h",$time,compare_o_ref,compare_o_dut); end
      if ((^status_o_ref !== 1'bx) && (status_o_ref !== status_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch status_o t=%0t ref=%h dut=%h",$time,status_o_ref,status_o_dut); end
      if ((^cause_o_ref !== 1'bx) && (cause_o_ref !== cause_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch cause_o t=%0t ref=%h dut=%h",$time,cause_o_ref,cause_o_dut); end
      if ((^epc_o_ref !== 1'bx) && (epc_o_ref !== epc_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch epc_o t=%0t ref=%h dut=%h",$time,epc_o_ref,epc_o_dut); end
      if ((^config_o_ref !== 1'bx) && (config_o_ref !== config_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch config_o t=%0t ref=%h dut=%h",$time,config_o_ref,config_o_dut); end
      if ((^prid_o_ref !== 1'bx) && (prid_o_ref !== prid_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch prid_o t=%0t ref=%h dut=%h",$time,prid_o_ref,prid_o_dut); end
      if ((^timer_int_o_ref !== 1'bx) && (timer_int_o_ref !== timer_int_o_dut)) begin errors=errors+1; if (errors<8) $display("mismatch timer_int_o t=%0t ref=%h dut=%h",$time,timer_int_o_ref,timer_int_o_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst=1'b1;
    we_i='0;
    waddr_i='0;
    raddr_i='0;
    data_i='0;
    excepttype_i='0;
    int_i='0;
    current_inst_addr_i='0;
    is_in_delayslot_i='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst=1'b0;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst=(i==205 || i==206) ? 1'b1 : 1'b0;
      we_i=(i%5==0);
      waddr_i=(i%7==0) ? 5'd9 : ((i%7==1) ? 5'd11 : ((i%7==2) ? 5'd12 : ((i%7==3) ? 5'd13 : ((i%7==4) ? 5'd14 : ((i%7==5) ? 5'd15 : 5'd16)))));
      raddr_i=(i%7==0) ? 5'd9 : ((i%7==1) ? 5'd11 : ((i%7==2) ? 5'd12 : ((i%7==3) ? 5'd13 : ((i%7==4) ? 5'd14 : ((i%7==5) ? 5'd15 : 5'd16)))));
      data_i=(waddr_i==5'd11) ? (count_o_ref+32'd3) : $urandom;
      excepttype_i=(i%33==0) ? 32'h1 : ((i%33==1) ? 32'h8 : ((i%33==2) ? 32'ha : ((i%33==3) ? 32'hc : ((i%33==4) ? 32'hd : ((i%33==5) ? 32'he : 0)))));
      int_i=$urandom;
      current_inst_addr_i=$urandom;
      is_in_delayslot_i=$urandom;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
