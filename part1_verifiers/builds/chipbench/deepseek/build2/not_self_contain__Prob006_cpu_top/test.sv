`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg reset_n;
  wire inputReady=1'b1;

  wire readM_r,readM_d;
  wire [15:0] address_r,address_d;
  wire [15:0] data_r,data_d;
  wire [15:0] num_inst_r,num_inst_d;
  wire [15:0] output_port_r,output_port_d;

  reg [15:0] prog [0:255];
  reg [15:0] dmem [0:255];
  reg [15:0] drive_r, drive_d;

  integer errors=0,samples=0,store_errors=0,guard=0,i;

  RefModule r(.readM(readM_r),.address(address_r),.data(data_r),.inputReady(inputReady),
    .reset_n(reset_n),.clk(clk),.num_inst(num_inst_r),.output_port(output_port_r));
  TopModule d(.readM(readM_d),.address(address_d),.data(data_d),.inputReady(inputReady),
    .reset_n(reset_n),.clk(clk),.num_inst(num_inst_d),.output_port(output_port_d));

  always @(*) begin
    drive_r = 16'hBEEF;
    if (readM_r) begin
      if (address_r[15:8] == 8'h00) drive_r = prog[address_r[7:0]];
      else if (address_r[15:8] == 8'h01) drive_r = dmem[address_r[7:0]];
      else drive_r = 16'bz;
    end
  end
  always @(*) begin
    drive_d = 16'hBEEF;
    if (readM_d) begin
      if (address_d[15:8] == 8'h00) drive_d = prog[address_d[7:0]];
      else if (address_d[15:8] == 8'h01) drive_d = dmem[address_d[7:0]];
      else drive_d = 16'bz;
    end
  end
  assign data_r = drive_r;
  assign data_d = drive_d;

  task check;
    begin
      #1;
      samples=samples+1;
      if ({readM_r,address_r,num_inst_r,output_port_r} !==
          {readM_d,address_d,num_inst_d,output_port_d}) begin
        errors=errors+1;
        if(errors<10) $display("Mismatch time=%0t ref=%b/%h/%d/%h dut=%b/%h/%d/%h",
          $time,readM_r,address_r,num_inst_r,output_port_r,readM_d,address_d,num_inst_d,output_port_d);
      end
      if (readM_r && (address_r[15:8] == 8'h02)) begin
        if (data_r !== data_d) begin
          store_errors=store_errors+1;
          if(store_errors<10) $display("Store-data mismatch time=%0t ref=%h dut=%h",$time,data_r,data_d);
        end
      end
    end
  endtask
  always @(posedge clk) check;

  initial begin
    for (i=0;i<256;i=i+1) begin prog[i]=16'h0000; dmem[i]=16'h0000; end
    dmem[8'h05]=16'h1234;
    prog[0]=16'h4105;  // ADI R1,R0,5
    prog[1]=16'h4603;  // ADI R2,R1,3
    prog[2]=16'hF6C0;  // ADD R3,R1,R2
    prog[3]=16'hFC1C;  // WWD R3
    prog[4]=16'h510F;  // ORI R1,R0,0x0F
    prog[5]=16'h6212;  // LHI R2,0x12
    prog[6]=16'hF6C2;  // AND R3,R1,R2
    prog[7]=16'hF41C;  // WWD R1
    prog[8]=16'hF0C4;  // NOT R3,R0
    prog[9]=16'h6001;  // LHI R0,0x0100
    prog[10]=16'h7105; // LWD R1,R0,5
    prog[11]=16'h4602; // ADI R2,R1,2
    prog[12]=16'h6002; // LHI R0,0x0200
    prog[13]=16'h4501; // ADI R1,R1,1
    prog[14]=16'h8104; // SWD R0,R1,4
    prog[15]=16'hF41C; // WWD R1
    prog[16]=16'hF541; // SUB R1,R1,R1
    prog[17]=16'h4507; // ADI R1,R1,7
    prog[18]=16'hFA81; // SUB R2,R2,R2
    prog[19]=16'h0602; // BNE R1,R2,2
    prog[20]=16'h4355;
    prog[21]=16'h4A07; // ADI R2,R2,7
    prog[22]=16'h1602; // BEQ R1,R2,2
    prog[23]=16'h4355;
    prog[24]=16'h0603; // BNE R1,R2,3 (not taken)
    prog[25]=16'h4301; // ADI R3,R0,1
    prog[26]=16'hF41C; // WWD R1
    prog[27]=16'hFFC1; // SUB R3,R3,R3
    prog[28]=16'h4FFF; // ADI R3,R3,-1
    prog[29]=16'h3C02; // BLZ R3,2
    prog[30]=16'h4555;
    prog[31]=16'h2402; // BGZ R1,2
    prog[32]=16'h4A55;
    prog[33]=16'hF41C; // WWD R1
    prog[34]=16'h9025; // JMP 37
    prog[35]=16'h4555;
    prog[36]=16'h4A55;
    prog[37]=16'hF41C; // WWD R1
    prog[38]=16'hA029; // JAL 41
    prog[39]=16'h4A55;
    prog[40]=16'hF81C; // WWD R2
    prog[41]=16'hFC1C; // WWD R3 (return address 39)
    prog[42]=16'hF001; // SUB R0,R0,R0
    prog[43]=16'h402E; // ADI R0,R0,46
    prog[44]=16'hF019; // JPR R0
    prog[45]=16'h4555;
    prog[46]=16'hF41C; // WWD R1
    prog[47]=16'hF001; // SUB R0,R0,R0
    prog[48]=16'h4034; // ADI R0,R0,52
    prog[49]=16'hF0DA; // JRL R0, save R3=50
    prog[50]=16'h4555;
    prog[51]=16'hF81C;
    prog[52]=16'hFC1C; // WWD R3 = 50
    prog[53]=16'hF05B; // RWD R1
    prog[54]=16'hF41C; // WWD R1 = input value
    prog[55]=16'hF01D; // HLT

    reset_n=0;
    check;
    repeat(5) @(negedge clk);
    @(negedge clk); reset_n=1;
    guard=0;
    while (num_inst_r < 16'd45 && guard < 20000) begin
      @(posedge clk); guard=guard+1;
    end
    repeat(10) @(negedge clk);
    @(negedge clk); reset_n=0;
    repeat(3) @(negedge clk);
    @(negedge clk); reset_n=1;
    repeat(20) @(negedge clk);
    if (guard >= 20000) begin
      errors=errors+1;
      $display("Program did not complete");
    end
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors+store_errors, samples);
  end
endmodule
