`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg reset_n = 0;
  reg inputReady = 0;
  wire readM_ref, readM_dut;
  wire [15:0] address_ref, address_dut;
  wire [15:0] data_ref, data_dut;
  wire [15:0] num_inst_ref, num_inst_dut;
  wire [15:0] output_port_ref, output_port_dut;

  reg [15:0] mem_ref [0:65535];
  reg [15:0] mem_dut [0:65535];
  assign data_ref = readM_ref ? mem_ref[address_ref] : 16'bz;
  assign data_dut = readM_dut ? mem_dut[address_dut] : 16'bz;

  always @(posedge clk) begin
    if (reset_n && !readM_ref && (data_ref !== 16'bz)) mem_ref[address_ref] <= data_ref;
    if (reset_n && !readM_dut && (data_dut !== 16'bz)) mem_dut[address_dut] <= data_dut;
  end

  RefModule r (.readM(readM_ref), .address(address_ref), .data(data_ref),
    .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
    .num_inst(num_inst_ref), .output_port(output_port_ref));
  TopModule d (.readM(readM_dut), .address(address_dut), .data(data_dut),
    .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
    .num_inst(num_inst_dut), .output_port(output_port_dut));

  integer errors = 0, samples = 0, i, j, ep, guard;
  reg checking = 0;
  reg ready_run = 0;
  always @(posedge clk) if (ready_run) inputReady <= ($urandom % 4 != 0);
  wire [64:0] ref_vec = {readM_ref, address_ref, data_ref, num_inst_ref, output_port_ref};
  wire [64:0] dut_vec = {readM_dut, address_dut, data_dut, num_inst_dut, output_port_dut};

  task check; begin
    if (checking) begin
      samples = samples + 1;
      if (ref_vec !== dut_vec) begin
        errors = errors + 1;
        if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
      end
    end
  end endtask
  always @(posedge clk) begin #1; check; end

  task setw(input [15:0] idx, input [15:0] val); begin
    mem_ref[idx] = val; mem_dut[idx] = val;
  end endtask
  task fill_nop; begin
    for (i = 0; i < 65536; i = i + 1) begin mem_ref[i] = 16'h4000; mem_dut[i] = 16'h4000; end
  end endtask

  initial begin
    inputReady = 0; reset_n = 0; checking = 0;

    // Episode 1: arithmetic, load/store, branch, jump-and-link, jpr, wwd
    fill_nop;
    setw(0, 16'h4005);  // ADI R0,R0,5
    setw(1, 16'h4103);  // ADI R1,R0,3
    setw(2, 16'h520F);  // ORI R2,R1,0x0f
    setw(3, 16'h63AB);  // LHI R3,0xab
    setw(4, 16'hF600);  // ADD R0,R1,R2
    setw(5, 16'hF81C);  // WWD R2
    setw(6, 16'h8210);  // SWD [R0+0x10],R2
    setw(7, 16'h7110);  // LWD R1,[R0+0x10]
    setw(8, 16'hF581);  // SUB R2,R1,R1
    setw(9, 16'h1502);  // BEQ R1,R1,+2
    setw(10,16'h4F01);  // skipped ADI R3,R3,1
    setw(11,16'hA014);  // JAL 20
    setw(12,16'h4001);  // ADI R0,R0,1
    setw(13,16'hF01D);  // HLT
    setw(20,16'h4207);  // ADI R2,R2,7
    setw(21,16'hFC19);  // JPR R3
    #20 reset_n = 1; inputReady = 1; ready_run = 1; checking = 1;
    repeat (220) @(posedge clk);
    checking = 0;
    @(negedge clk); ready_run = 0; inputReady = 0; reset_n = 0; #1; checking = 1; check; checking = 0; #2;

    // Episode 2: branches, jmp, jrl/jpr
    ready_run = 0; inputReady = 0; reset_n = 0; fill_nop;
    setw(0, 16'h400A);  // ADI R0,R0,10
    setw(1, 16'h4114);  // ADI R1,R1,20
    setw(2, 16'h0102);  // BNE R0,R1,+2
    setw(3, 16'h4201);  // skipped
    setw(4, 16'h2402);  // BGZ R1,+2
    setw(5, 16'h4202);  // skipped
    setw(6, 16'hF1C1);  // SUB R3,R0,R1
    setw(7, 16'h3402);  // BLZ R3,+2
    setw(8, 16'h4203);  // skipped
    setw(9, 16'h900E);  // JMP 14
    setw(14,16'hF49A);  // JRL R2,R1 (return addr 15)
    setw(15,16'h4101);  // ADI R1,R1,1 (return)
    setw(16,16'hF01D);  // HLT
    setw(20,16'h4001);  // ADI R0,R0,1
    setw(21,16'hF819);  // JPR R2
    #20 reset_n = 1; inputReady = 1; ready_run = 1; checking = 1;
    repeat (240) @(posedge clk);
    checking = 0;
    @(negedge clk); ready_run = 0; inputReady = 0; reset_n = 0; #1; checking = 1; check; checking = 0; #2;

    // Episode 3: bitwise and shifts
    ready_run = 0; inputReady = 0; reset_n = 0; fill_nop;
    setw(0, 16'h400F);  // ADI R0,R0,15
    setw(1, 16'h4103);  // ADI R1,R1,3
    setw(2, 16'hF181);  // SUB R2,R0,R1
    setw(3, 16'hF1C2);  // AND R3,R0,R1
    setw(4, 16'hF183);  // ORR R2,R0,R1
    setw(5, 16'hF044);  // NOT R1,R0
    setw(6, 16'hF485);  // TCP R2,R1
    setw(7, 16'hF0C6);  // SHL R3,R0
    setw(8, 16'hF4C7);  // SHR R3,R1
    setw(9, 16'hF81C);  // WWD R2
    setw(10,16'hFC1C);  // WWD R3
    setw(11,16'hF01D);  // HLT
    #20 reset_n = 1; inputReady = 1; ready_run = 1; checking = 1;
    repeat (240) @(posedge clk);
    checking = 0;

    // Episode 4: pseudo-random instruction stream (different seeds per memory)
    ready_run = 0; inputReady = 0; reset_n = 0;
    for (i = 0; i < 65536; i = i + 1) begin
      j = $urandom; mem_ref[i] = j; mem_dut[i] = j;
    end
    mem_ref[0] = 16'h4000; mem_dut[0] = 16'h4000;
    mem_ref[1] = 16'h4000; mem_dut[1] = 16'h4000;
    #20 reset_n = 1; inputReady = 1; ready_run = 1; checking = 1;
    repeat (450) @(posedge clk);
    checking = 0;
    $finish;
  end

  initial begin
    #2000000 $display("TIMEOUT"); $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
