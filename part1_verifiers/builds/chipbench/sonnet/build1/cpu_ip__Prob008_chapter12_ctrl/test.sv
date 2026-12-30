`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b0;
  reg [31:0] excepttype_i = 32'd0;
  reg [31:0] cp0_epc_i = 32'd0;
  reg stallreq_from_if = 1'b0;
  reg stallreq_from_id = 1'b0;
  reg stallreq_from_ex = 1'b0;
  reg stallreq_from_mem = 1'b0;
  wire [31:0] new_pc_r, new_pc_d;
  wire flush_r, flush_d;
  wire [5:0] stall_r, stall_d;

  RefModule ref0 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_r), .flush(flush_r), .stall(stall_r));
  TopModule dut (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_d), .flush(flush_d), .stall(stall_d));
  wire [38:0] rv = {new_pc_r, flush_r, stall_r};
  wire [38:0] dv = {new_pc_d, flush_d, stall_d};
  wire [38:0] cmask = (rst || (excepttype_i==32'h1) || (excepttype_i==32'h8) || (excepttype_i==32'ha) || (excepttype_i==32'hd) || (excepttype_i==32'hc) || (excepttype_i==32'he) || (excepttype_i==32'h0 && !stallreq_from_if && !stallreq_from_id && !stallreq_from_ex && !stallreq_from_mem)) ? 39'h7FFFFFFFFF : 39'h000000007F;
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [38:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, j;
    reg [31:0] ex [0:11];
    ex[0]=32'h0; ex[1]=32'h1; ex[2]=32'h8; ex[3]=32'ha; ex[4]=32'hd; ex[5]=32'hc; ex[6]=32'he; ex[7]=32'h2; ex[8]=32'h80000001; ex[9]=32'h10; ex[10]=32'h9; ex[11]=32'hf;
    // exhaustive over the control inputs for each exception code
    for (j = 0; j < 12; j = j + 1)
      for (i = 0; i < 32; i = i + 1) begin
        excepttype_i = ex[j]; cp0_epc_i = $urandom | 32'h1;
        rst = i[4]; stallreq_from_if = i[3]; stallreq_from_id = i[2]; stallreq_from_ex = i[1]; stallreq_from_mem = i[0];
        cyc;
      end
    for (i = 0; i < 3000; i = i + 1) begin
      rst = (($urandom % 10) == 0);
      case ($urandom % 4)
        0: excepttype_i = 0;
        1: excepttype_i = ex[$urandom % 12];
        2: excepttype_i = 0;
        default: excepttype_i = $urandom;
      endcase
      cp0_epc_i = $urandom;
      stallreq_from_if = $urandom; stallreq_from_id = $urandom; stallreq_from_ex = $urandom; stallreq_from_mem = $urandom;
      cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
