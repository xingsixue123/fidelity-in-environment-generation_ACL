`timescale 1ns/1ps
module tb;
  reg rst;
  reg [31:0] excepttype_i, cp0_epc_i;
  reg stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
  wire [31:0] new_pc_r, new_pc_d;
  wire flush_r, flush_d;
  wire [5:0] stall_r, stall_d;
  integer errors = 0, samples = 0, k;

  RefModule r(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
    .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
    .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
    .new_pc(new_pc_r), .flush(flush_r), .stall(stall_r));
  TopModule d(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
    .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
    .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
    .new_pc(new_pc_d), .flush(flush_d), .stall(stall_d));

  task automatic apply;
    input rs;
    input [31:0] ex, epc;
    input [3:0] sr;
    begin
      rst=rs; excepttype_i=ex; cp0_epc_i=epc;
      {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=sr;
      #1;
      samples=samples+1;
      if ({new_pc_r,flush_r,stall_r} !== {new_pc_d,flush_d,stall_d}) begin
        errors=errors+1;
        if(errors<8) $display("Mismatch rst=%b ex=%h epc=%h sr=%b ref=%h/%b/%b dut=%h/%b/%b",
          rs,ex,epc,sr,new_pc_r,flush_r,stall_r,new_pc_d,flush_d,stall_d);
      end
    end
  endtask

  initial begin
    rst=0; excepttype_i=0; cp0_epc_i=0;
    stallreq_from_if=0; stallreq_from_id=0; stallreq_from_ex=0; stallreq_from_mem=0;
    apply(1,32'h1,32'h12345678,4'h0);
    apply(0,32'h0,32'h0,4'h0);
    apply(0,32'h1,32'h0,4'h0);
    apply(0,32'h8,32'h0,4'h0);
    apply(0,32'hA,32'h0,4'h0);
    apply(0,32'hC,32'h0,4'h0);
    apply(0,32'hD,32'h0,4'h0);
    apply(0,32'hE,32'hDEADBEEF,4'h0);
    apply(0,32'h0,32'h0,4'h1);
    apply(0,32'h0,32'h0,4'h2);
    apply(0,32'h0,32'h0,4'h4);
    apply(0,32'h0,32'h0,4'h8);
    for (k=0;k<1000;k=k+1) begin
      case ($urandom%7)
        0: apply(0,32'h0,0,$urandom);
        1: apply(0,32'h1,0,$urandom);
        2: apply(0,32'h8,0,$urandom);
        3: apply(0,32'hA,0,$urandom);
        4: apply(0,32'hC,0,$urandom);
        5: apply(0,32'hD,0,$urandom);
        default: apply(0,32'hE,$urandom,$urandom);
      endcase
    end
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
