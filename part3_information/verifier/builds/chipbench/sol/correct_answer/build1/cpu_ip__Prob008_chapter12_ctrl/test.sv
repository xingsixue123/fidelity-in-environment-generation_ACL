`timescale 1ns/1ps
module tb;
  reg  rst;
  reg [31:0] excepttype_i;
  reg [31:0] cp0_epc_i;
  reg  stallreq_from_if;
  reg  stallreq_from_id;
  reg  stallreq_from_ex;
  reg  stallreq_from_mem;
  wire [31:0] ref_new_pc, dut_new_pc;
  wire  ref_flush, dut_flush;
  wire [5:0] ref_stall, dut_stall;
  RefModule ref_u (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(ref_new_pc), .flush(ref_flush), .stall(ref_stall));
  TopModule dut_u (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(dut_new_pc), .flush(dut_flush), .stall(dut_stall));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_new_pc !== dut_new_pc) || (ref_flush !== dut_flush) || (ref_stall !== dut_stall)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial excepttype_i=0;
  initial cp0_epc_i=0;
  initial stallreq_from_if=0;
  initial stallreq_from_id=0;
  initial stallreq_from_ex=0;
  initial stallreq_from_mem=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst=1;
    #2;
    testing=1;
    for (i=0;i<500;i=i+1) begin
      rst=(i%31==0);
      excepttype_i=(i%16<8)?0:((i%16==8)?1:((i%16==9)?8:((i%16==10)?10:((i%16==11)?12:((i%16==12)?13:((i%16==13)?14:32'hff))))));
      cp0_epc_i=$urandom;
      stallreq_from_if=$urandom;
      stallreq_from_id=$urandom;
      stallreq_from_ex=$urandom;
      stallreq_from_mem=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
