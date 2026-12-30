`timescale 1 ps/1 ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  logic reset_n;
  logic inputReady;
  wire readM_ref, readM_dut;
  wire [15:0] address_ref, address_dut;
  wire [15:0] num_inst_ref, num_inst_dut;
  wire [15:0] output_port_ref, output_port_dut;
  wire [15:0] data;
  integer clocks;
  integer errors;
  initial begin clocks = 0; errors = 0; end
  wire tb_match = (readM_ref === readM_dut) && (address_ref === address_dut) &&
                  (num_inst_ref === num_inst_dut) && (output_port_ref === output_port_dut);

  reg drive_en;
  reg [15:0] drive_data;
  assign data = drive_en ? drive_data : 16'bz;

  reg [15:0] mem [0:255];
  integer k;
  initial begin
    mem[0] = 16'h4115; // ADI r1,r0,#5
    mem[1] = 16'h6212; // LHI r2,#0x12
    mem[2] = 16'h8002; // SWD mem[r1+0]=r2
    mem[3] = 16'h7320; // LWD r3=mem[r1+0]
    mem[4] = 16'h0041; // BEQ r0,r1,+1 (not taken initially)
    mem[5] = 16'hfc1c; // WWD r3
    mem[6] = 16'hf01d; // HLT
    for (k=8; k<256; k=k+1) mem[k] = 16'h0000 + k;
  end

  always @* begin
    drive_en = 0;
    drive_data = 0;
    if (inputReady && readM_dut) begin
      drive_en = 1;
      drive_data = mem[address_dut];
    end else if (inputReady && !readM_dut && address_dut < 256 && (|data)) begin
      mem[address_dut] = data;
    end
  end

  task do_fetch;
    begin
      @(negedge clk); inputReady = 1;
      @(posedge clk); inputReady <= 0;
    end
  endtask

  task do_store_load;
    begin
      @(posedge clk);
      @(negedge clk); inputReady = 1;
      @(posedge clk); inputReady <= 0;
    end
  endtask

  RefModule good1 (.readM(readM_ref), .address(address_ref), .data(data),
                   .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
                   .num_inst(num_inst_ref), .output_port(output_port_ref));

  TopModule top_module1 (.readM(readM_dut), .address(address_dut), .data(data),
                         .inputReady(inputReady), .reset_n(reset_n), .clk(clk),
                         .num_inst(num_inst_dut), .output_port(output_port_dut));

  wire do_store = inputReady && !readM_dut && address_dut < 256 && (|data);
  always @(posedge clk or negedge clk or negedge reset_n or posedge do_store) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end

  initial begin
    reset_n = 0;
    inputReady = 0;
    @(posedge clk); #1 reset_n = 1;
    do_fetch;                      // ADI
    @(posedge clk); do_fetch;      // LHI
    @(posedge clk); do_fetch;      // SWD
    do_store_load;
    @(posedge clk); do_fetch;      // LWD
    do_store_load;
    @(posedge clk); do_fetch;      // BEQ
    @(posedge clk); do_fetch;      // WWD r3
    @(posedge clk); do_fetch;      // HLT
    repeat (20) @(posedge clk);
    #1;
  end

  final begin
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end

  initial begin
    #800000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
