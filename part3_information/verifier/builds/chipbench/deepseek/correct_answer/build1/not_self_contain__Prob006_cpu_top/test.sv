`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg reset_n = 0;
  reg inputReady = 1;
  wire readM_ref, readM_dut;
  wire [15:0] address_ref, address_dut;
  wire [15:0] num_inst_ref, num_inst_dut;
  wire [15:0] output_port_ref, output_port_dut;
  wire [15:0] data_ref, data_dut;
  reg [15:0] mem_ref [0:1023];
  reg [15:0] mem_dut [0:1023];
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({readM_ref, address_ref, data_ref, num_inst_ref, output_port_ref} !==
          {readM_dut, address_dut, data_dut, num_inst_dut, output_port_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  function [15:0] RI;
    input [3:0] op;
    input [1:0] rs;
    input [1:0] rt;
    input [1:0] rd;
    input [5:0] fn;
    begin RI = {op, rs, rt, rd, fn}; end
  endfunction
  function [15:0] II;
    input [3:0] op;
    input [1:0] rs;
    input [1:0] rt;
    input [7:0] imm;
    begin II = {op, rs, rt, imm}; end
  endfunction
  assign data_ref = readM_ref ? mem_ref[address_ref[9:0]] : 16'bz;
  assign data_dut = readM_dut ? mem_dut[address_dut[9:0]] : 16'bz;
  RefModule gold (.readM(readM_ref), .address(address_ref), .data(data_ref),
    .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
    .num_inst(num_inst_ref), .output_port(output_port_ref));
  TopModule dut (.readM(readM_dut), .address(address_dut), .data(data_dut),
    .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
    .num_inst(num_inst_dut), .output_port(output_port_dut));
  always @(posedge clk) begin
    if (reset_n && readM_ref === 1'b0 && data_ref !== 16'bz)
      mem_ref[address_ref[9:0]] <= data_ref;
    if (reset_n && readM_dut === 1'b0 && data_dut !== 16'bz)
      mem_dut[address_dut[9:0]] <= data_dut;
  end
  initial begin
    integer i;
    for (i=0; i<1024; i=i+1) begin
      mem_ref[i] = 16'd0;
      mem_dut[i] = 16'd0;
    end
    mem_ref[0] = II(4'd6, 2'd0, 2'd1, 8'd1);      // LHI R1, 1  -> 0x0100
    mem_ref[1] = II(4'd4, 2'd0, 2'd2, 8'd5);      // ADI R2, R0, 5
    mem_ref[2] = II(4'd4, 2'd0, 2'd3, 8'd3);      // ADI R3, R0, 3
    mem_ref[3] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd0);// ADD R0 = R2 + R3
    mem_ref[4] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd1);// SUB R0 = R2 - R3
    mem_ref[5] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd2);// AND
    mem_ref[6] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd3);// ORR
    mem_ref[7] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd4);// NOT R0 = ~R2
    mem_ref[8] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd5);// TCP R0 = -R2
    mem_ref[9] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd6);// SHL R0 = R2 << 1
    mem_ref[10] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd7);// SHR R0 = R2 >>> 1
    mem_ref[11] = II(4'd5, 2'd2, 2'd3, 8'h0f);     // ORI R3 = R2 | 0x0f
    mem_ref[12] = II(4'd8, 2'd1, 2'd2, 8'd4);      // SWD [R1+4] = R2
    mem_ref[13] = II(4'd7, 2'd1, 2'd3, 8'd4);      // LWD R3 = [R1+4]
    mem_ref[14] = RI(4'd15, 2'd3, 2'd0, 2'd0, 6'd28);// WWD R3
    mem_ref[15] = II(4'd1, 2'd2, 2'd2, 8'd2);      // BEQ R2,R2,+2 (taken)
    mem_ref[16] = II(4'd4, 2'd0, 2'd0, 8'd99);     // skipped
    mem_ref[17] = II(4'd4, 2'd0, 2'd0, 8'd7);
    mem_ref[18] = II(4'd0, 2'd2, 2'd2, 8'd3);      // BNE R2,R2 (not taken)
    mem_ref[19] = II(4'd4, 2'd0, 2'd0, 8'd8);
    mem_ref[20] = II(4'd2, 2'd2, 2'd0, 8'd2);      // BGZ R2,+2 (taken)
    mem_ref[21] = II(4'd4, 2'd0, 2'd0, 8'd111);    // skipped
    mem_ref[22] = II(4'd3, 2'd2, 2'd0, 8'd2);      // BLZ R2 (not taken)
    mem_ref[23] = II(4'd4, 2'd0, 2'd0, 8'd9);
    mem_ref[24] = II(4'd9, 2'd0, 2'd0, 8'd27);     // JMP 27
    mem_ref[25] = II(4'd4, 2'd0, 2'd0, 8'd222);    // skipped
    mem_ref[26] = II(4'd4, 2'd0, 2'd0, 8'd223);    // skipped
    mem_ref[27] = II(4'd10, 2'd0, 2'd0, 8'd30);    // JAL 30, R3=28
    mem_ref[28] = II(4'd4, 2'd0, 2'd0, 8'd224);    // skipped
    mem_ref[29] = II(4'd4, 2'd0, 2'd0, 8'd225);    // skipped
    mem_ref[30] = RI(4'd15, 2'd3, 2'd0, 2'd0, 6'd28);// WWD R3 -> 28
    mem_ref[31] = II(4'd4, 2'd0, 2'd0, 8'd34);     // R0 = 34
    mem_ref[32] = RI(4'd15, 2'd0, 2'd0, 2'd2, 6'd26);// JRL R2, R0 -> R2=33, PC=34
    mem_ref[33] = II(4'd4, 2'd0, 2'd0, 8'd227);    // skipped
    mem_ref[34] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd28);// WWD R2 -> 33
    mem_ref[35] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd29);// HLT
    for (i=0; i<1024; i=i+1) mem_dut[i] = mem_ref[i];
    #1 check;
    @(negedge clk); reset_n = 1;
    @(negedge clk); #1 check;
    repeat(300) begin
      @(negedge clk);
      #1 check;
    end
    // second program: observe ALU results through WWD
    @(negedge clk); reset_n = 0; #1 check;
    for (i=0; i<1024; i=i+1) begin mem_ref[i]=16'd0; mem_dut[i]=16'd0; end
    mem_ref[0] = II(4'd6, 2'd0, 2'd1, 8'd1);      // LHI R1, 1
    mem_ref[1] = II(4'd4, 2'd0, 2'd2, 8'd5);      // ADI R2, R0, 5
    mem_ref[2] = II(4'd4, 2'd0, 2'd3, 8'd3);      // ADI R3, R0, 3
    mem_ref[3] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd0);// ADD R0 = 8
    mem_ref[4] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[5] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd1);// SUB R0 = 2
    mem_ref[6] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[7] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd2);// AND R0 = 1
    mem_ref[8] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[9] = RI(4'd15, 2'd2, 2'd3, 2'd0, 6'd3);// ORR R0 = 7
    mem_ref[10] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[11] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd4);// NOT R0 = ~5
    mem_ref[12] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[13] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd5);// TCP R0 = -5
    mem_ref[14] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[15] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd6);// SHL R0 = 10
    mem_ref[16] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[17] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd7);// SHR R0 = 2
    mem_ref[18] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd28);// WWD R0
    mem_ref[19] = II(4'd5, 2'd2, 2'd3, 8'h0f);     // ORI R3 = 15
    mem_ref[20] = RI(4'd15, 2'd3, 2'd0, 2'd0, 6'd28);// WWD R3
    mem_ref[21] = II(4'd4, 2'd3, 2'd3, 8'd1);      // ADI R3 = 16
    mem_ref[22] = RI(4'd15, 2'd3, 2'd0, 2'd0, 6'd28);// WWD R3
    mem_ref[23] = II(4'd6, 2'd0, 2'd2, 8'd2);      // LHI R2 = 0x0200
    mem_ref[24] = RI(4'd15, 2'd2, 2'd0, 2'd0, 6'd28);// WWD R2
    mem_ref[25] = RI(4'd15, 2'd0, 2'd0, 2'd0, 6'd29);// HLT
    for (i=0; i<1024; i=i+1) mem_dut[i] = mem_ref[i];
    @(negedge clk); reset_n = 1;
    @(negedge clk); #1 check;
    repeat(200) begin
      @(negedge clk);
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
