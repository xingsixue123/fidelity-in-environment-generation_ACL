`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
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
  RefModule ref_inst (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(ref_new_pc), .flush(ref_flush), .stall(ref_stall));
  TopModule dut_inst (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(dut_new_pc), .flush(dut_flush), .stall(dut_stall));
  task check;
    begin
      samples=samples+1;
      if ({ref_new_pc, ref_flush, ref_stall} !== {dut_new_pc, dut_flush, dut_stall}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=1;
  initial excepttype_i=0;
  initial cp0_epc_i=0;
  initial stallreq_from_if=0;
  initial stallreq_from_id=0;
  initial stallreq_from_ex=0;
  initial stallreq_from_mem=0;
  initial begin
    #2;
    check;
    rst=0;
    repeat (800) begin
      #5;
      case ($urandom%7)
        0: excepttype_i=0;
        1: excepttype_i=1;
        2: excepttype_i=8;
        3: excepttype_i=10;
        4: excepttype_i=12;
        5: excepttype_i=13;
        6: excepttype_i=14;
      endcase
      cp0_epc_i=$urandom;
      stallreq_from_if=($urandom%4==0);
      stallreq_from_id=($urandom%4==0);
      stallreq_from_ex=($urandom%4==0);
      stallreq_from_mem=($urandom%4==0);
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
