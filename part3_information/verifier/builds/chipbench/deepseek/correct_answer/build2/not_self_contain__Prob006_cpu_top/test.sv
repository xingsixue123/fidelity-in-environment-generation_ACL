`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  wire        readM_ref, readM_dut;
  wire [15:0] address_ref, address_dut;
  wire [15:0] data_ref, data_dut;
  reg         inputReady;
  reg         reset_n;
  wire [15:0] num_inst_ref, num_inst_dut;
  wire [15:0] output_port_ref, output_port_dut;

  reg [15:0] mem [0:65535];

  assign data_ref = readM_ref ? mem[address_ref] : 16'bz;
  assign data_dut = readM_dut ? mem[address_dut] : 16'bz;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({readM_ref, address_ref, num_inst_ref, output_port_ref} !==
            {readM_dut, address_dut, num_inst_dut, output_port_dut}) begin
          errors = errors + 1;
          if (errors <= 20)
            $display("MISMATCH t=%0t ref={%b,%h,%h,%h} dut={%b,%h,%h,%h}", $time,
                     readM_ref, address_ref, num_inst_ref, output_port_ref,
                     readM_dut, address_dut, num_inst_dut, output_port_dut);
        end
      end
    end
  endtask

  RefModule ref_module (
      .readM(readM_ref), .address(address_ref), .data(data_ref),
      .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
      .num_inst(num_inst_ref), .output_port(output_port_ref));

  TopModule dut (
      .readM(readM_dut), .address(address_dut), .data(data_dut),
      .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
      .num_inst(num_inst_dut), .output_port(output_port_dut));

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin : init_mem
    integer i;
    for (i = 0; i < 65536; i = i + 1)
      mem[i] = 16'h0000;

    // Program memory.  Register file has four 16-bit registers r0..r3.
    // Fields: opcode[15:12], rs[11:10], rt[9:8], rd[7:6], imm[7:0], func[5:0].
    mem[ 0] = 16'h4105;  // ADI r1, r0, 5
    mem[ 1] = 16'h4203;  // ADI r2, r0, 3
    mem[ 2] = 16'hF6C0;  // ADD r3, r1, r2
    mem[ 3] = 16'hFC1C;  // WWD r3
    mem[ 4] = 16'hF6C1;  // SUB r3, r1, r2
    mem[ 5] = 16'hFC1C;  // WWD r3
    mem[ 6] = 16'hF6C2;  // AND r3, r1, r2
    mem[ 7] = 16'hFC1C;  // WWD r3
    mem[ 8] = 16'hF6C3;  // ORR r3, r1, r2
    mem[ 9] = 16'hFC1C;  // WWD r3
    mem[10] = 16'hF4C4;  // NOT r3, r1
    mem[11] = 16'hFC1C;  // WWD r3
    mem[12] = 16'hF4C5;  // TCP r3, r1
    mem[13] = 16'hFC1C;  // WWD r3
    mem[14] = 16'hF4C6;  // SHL r3, r1
    mem[15] = 16'hFC1C;  // WWD r3
    mem[16] = 16'hF4C7;  // SHR r3, r1
    mem[17] = 16'hFC1C;  // WWD r3
    mem[18] = 16'h53AA;  // ORI r3, r0, 0xAA
    mem[19] = 16'hFC1C;  // WWD r3
    mem[20] = 16'h6312;  // LHI r3, 0x12
    mem[21] = 16'hFC1C;  // WWD r3
    mem[22] = 16'h8340;  // SWD MEM[r0+0x40], r3
    mem[23] = 16'h7340;  // LWD r3, MEM[r0+0x40]
    mem[24] = 16'hFC1C;  // WWD r3
    mem[25] = 16'h0602;  // BNE r1, r2, +2   (taken; skips 26)
    mem[26] = 16'h4355;  // ADI r3, r0, 0x55 (skipped)
    mem[27] = 16'h1602;  // BEQ r1, r2, +2   (not taken)
    mem[28] = 16'h2403;  // BGZ r1, +3       (taken; skips 29,30)
    mem[29] = 16'h4366;  // ADI r3, r0, 0x66 (skipped)
    mem[30] = 16'h4377;  // ADI r3, r0, 0x77 (skipped)
    mem[31] = 16'h3403;  // BLZ r1, +3       (not taken)
    mem[32] = 16'h9022;  // JMP 34           (skips 33)
    mem[33] = 16'h4333;  // ADI r3, r0, 0x33 (skipped)
    mem[34] = 16'hA025;  // JAL r3, 37       (r3 = 35)
    mem[35] = 16'h4344;  // ADI r3, r0, 0x44 (skipped)
    mem[36] = 16'h4355;  // ADI r3, r0, 0x55 (skipped)
    mem[37] = 16'hFC1C;  // WWD r3
    mem[38] = 16'hF41C;  // WWD r1
    mem[39] = 16'hF81C;  // WWD r2
    mem[40] = 16'hF01D;  // HLT
    mem[41] = 16'hF01D;  // HLT
    mem[42] = 16'hF01D;  // HLT

    mem[16'h0040] = 16'h1234;  // data for the LWD instruction
  end

  initial begin : stim
    reset_n = 0; inputReady = 1;
    #1; check_en = 1;
    repeat (4) @(posedge clk);
    @(negedge clk); reset_n = 1;
    repeat (400) @(posedge clk);
    // Reset and execute the program again.
    @(negedge clk); reset_n = 0;
    repeat (4) @(posedge clk);
    @(negedge clk); reset_n = 1;
    repeat (400) @(posedge clk);
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
