`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;   // posedges at 5,15,..; negedges at 10,20,..

  reg rst;
  reg [31:0] excepttype_i;
  reg [31:0] cp0_epc_i;
  reg stallreq_from_if;
  reg stallreq_from_id;
  reg stallreq_from_ex;
  reg stallreq_from_mem;
  wire [31:0] new_pc_r;
  wire [31:0] new_pc_d;
  wire flush_r;
  wire flush_d;
  wire [5:0] stall_r;
  wire [5:0] stall_d;

  RefModule ref_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_r), .flush(flush_r), .stall(stall_r));
  TopModule dut_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_d), .flush(flush_d), .stall(stall_d));

  // reference X is don't-care per bit (wildcard equality); DUT X/Z against a known reference bit is a mismatch
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  wire [38:0] vr_raw = {new_pc_r, flush_r, stall_r};
  wire [38:0] vd = {new_pc_d, flush_d, stall_d};
  wire [38:0] vr = vr_raw;

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({217'b0, vr}, {217'b0, vd})) errors = errors + 1;
      #5;
    end
  end

  // inputs are driven 2 ns after a posedge
  integer n, k, j;
  initial begin
    rst <= 1; excepttype_i <= 0; cp0_epc_i <= 0; stallreq_from_if <= 0; stallreq_from_id <= 0; stallreq_from_ex <= 0; stallreq_from_mem <= 0;
    @(posedge clk); #2;

    begin : main
      reg [31:0] ex [0:6];
      integer ie, is, ir, rep;
      ex[0]=32'h0; ex[1]=32'h1; ex[2]=32'h8; ex[3]=32'ha; ex[4]=32'hd; ex[5]=32'hc; ex[6]=32'he;
      // exhaustive: rst x exception x 16 stall-request combinations, several EPC values
      for (rep = 0; rep < 4; rep = rep + 1)
        for (ir = 0; ir < 2; ir = ir + 1)
          for (ie = 0; ie < 7; ie = ie + 1)
            for (is = 0; is < 16; is = is + 1) begin
              rst = ir[0]; excepttype_i = ex[ie];
              {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = is[3:0];
              cp0_epc_i = (rep == 0) ? 32'h0 : (rep == 1) ? 32'hffffffff : $urandom;
              @(posedge clk); #2;
            end
      // random mix, exceptions are rare-ish, rst rare
      for (n = 0; n < 6000; n = n + 1) begin
        rst = ($urandom % 10 == 0);
        excepttype_i = ($urandom % 3 == 0) ? ex[$urandom % 7] : 32'h0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = $urandom;
        cp0_epc_i = $urandom;
        @(posedge clk); #2;
      end
    end

    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
