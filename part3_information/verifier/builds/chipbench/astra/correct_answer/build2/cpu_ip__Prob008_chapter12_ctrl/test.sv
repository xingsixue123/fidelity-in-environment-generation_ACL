`timescale 1ns/1ps
module tb;
  reg rst = 0;
  reg [31:0] excepttype_i = 0;
  reg [31:0] cp0_epc_i = 0;
  reg stallreq_from_if = 0;
  reg stallreq_from_id = 0;
  reg stallreq_from_ex = 0;
  reg stallreq_from_mem = 0;
  wire [31:0] new_pc_ref, new_pc_dut;
  wire flush_ref, flush_dut;
  wire [5:0] stall_ref, stall_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h5384540f;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
  TopModule dut (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if (((rst || excepttype_i==0 || excepttype_i==1 || excepttype_i==8 || excepttype_i==10 || excepttype_i==12 || excepttype_i==13 || excepttype_i==14)) && (new_pc_dut !== new_pc_ref)) begin
          bad=1;
          if(errors<8) $display("new_pc at %0t: expected %h, got %h", $time, new_pc_ref, new_pc_dut);
        end
        if ((1) && (flush_dut !== flush_ref)) begin
          bad=1;
          if(errors<8) $display("flush at %0t: expected %h, got %h", $time, flush_ref, flush_dut);
        end
        if ((1) && (stall_dut !== stall_ref)) begin
          bad=1;
          if(errors<8) $display("stall at %0t: expected %h, got %h", $time, stall_ref, stall_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<2;i=i+1) for(j=0;j<16;j=j+1) for(k=0;k<10;k=k+1) begin
      rst=i; {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=j;
      case(k) 0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;default:excepttype_i=rng(0);endcase
      cp0_epc_i=rng(0); tick();
    end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
