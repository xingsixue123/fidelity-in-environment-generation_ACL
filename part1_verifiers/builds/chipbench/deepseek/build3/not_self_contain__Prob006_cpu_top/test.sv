`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg reset_n;
    wire readM1, readM2;
    wire [15:0] address1, address2, data1, data2, num1, num2, outp1, outp2;
    reg [15:0] imem [0:255];
    reg [15:0] dmem1 [0:255];
    reg [15:0] dmem2 [0:255];
    reg [15:0] bus1, bus2;
    reg oe1, oe2;
    wire inrdy1 = 1'b1, inrdy2 = 1'b1;
    assign data1 = oe1 ? bus1 : 16'bz;
    assign data2 = oe2 ? bus2 : 16'bz;
    integer errors=0,samples=0,i;

    RefModule refcpu(.readM(readM1),.address(address1),.data(data1),.inputReady(inrdy1),.reset_n(reset_n),.clk(clk),.num_inst(num1),.output_port(outp1));
    TopModule dutcpu(.readM(readM2),.address(address2),.data(data2),.inputReady(inrdy2),.reset_n(reset_n),.clk(clk),.num_inst(num2),.output_port(outp2));

    always @* begin
        oe1 = 1'b1; bus1 = 16'd0;
        if (address1 < 16'h0100) bus1 = imem[address1[7:0]];
        else if (readM1) bus1 = dmem1[address1[7:0]];
        else oe1 = 1'b0;
    end
    always @* begin
        oe2 = 1'b1; bus2 = 16'd0;
        if (address2 < 16'h0100) bus2 = imem[address2[7:0]];
        else if (readM2) bus2 = dmem2[address2[7:0]];
        else oe2 = 1'b0;
    end

    always @(posedge clk) begin
        if (reset_n && !readM1 && address1 >= 16'h0100 && data1 !== 16'bz)
            dmem1[address1[7:0]] <= data1;
        if (reset_n && !readM2 && address2 >= 16'h0100 && data2 !== 16'bz)
            dmem2[address2[7:0]] <= data2;
    end

    always @(posedge clk) begin
        #1; samples=samples+1;
        if ({readM1,address1,data1,num1,outp1}!=={readM2,address2,data2,num2,outp2}) begin
            errors=errors+1;
            if(errors<10) $display("bad t=%0t ref=%b/%h/%h/%0d/%h dut=%b/%h/%h/%0d/%h",$time,readM1,address1,data1,num1,outp1,readM2,address2,data2,num2,outp2);
        end
    end

    always @(negedge reset_n) begin
        #1; samples=samples+1;
        if ({readM1,address1,data1,num1,outp1}!=={readM2,address2,data2,num2,outp2}) errors=errors+1;
    end

    function [15:0] RI(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        begin RI = {op,rs,rt,imm}; end
    endfunction
    function [15:0] RR(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] fun);
        begin RR = {4'hF,rs,rt,rd,fun}; end
    endfunction

    initial begin
        reset_n=0;
        for(i=0;i<256;i=i+1) begin imem[i]=16'hF01D; dmem1[i]=16'd0; dmem2[i]=16'd0; end
        imem[0]  = RI(4'd4,2'd0,2'd1,8'd5);      // R1 = 5
        imem[1]  = RI(4'd4,2'd0,2'd2,8'd3);      // R2 = 3
        imem[2]  = RR(2'd1,2'd2,2'd3,6'd0);      // R3 = R1 + R2
        imem[3]  = RR(2'd1,2'd2,2'd3,6'd1);      // R3 = R1 - R2
        imem[4]  = RR(2'd1,2'd2,2'd3,6'd2);      // R3 = R1 & R2
        imem[5]  = RR(2'd1,2'd2,2'd3,6'd3);      // R3 = R1 | R2
        imem[6]  = RR(2'd1,2'd0,2'd3,6'd4);      // R3 = ~R1
        imem[7]  = RI(4'd6,2'd0,2'd0,8'h12);     // R0 = 0x1200
        imem[8]  = RI(4'd5,2'd0,2'd0,8'h34);     // R0 = 0x1234
        imem[9]  = RI(4'd6,2'd0,2'd3,8'h01);     // R3 = 0x0100
        imem[10] = RI(4'd8,2'd3,2'd0,8'h00);     // mem[0x100] = R0
        imem[11] = RI(4'd7,2'd3,2'd0,8'h00);     // R0 = mem[0x100]
        imem[12] = RR(2'd0,2'd0,2'd3,6'd6);      // R3 = R0 << 1
        imem[13] = RI(4'd0,2'd1,2'd2,8'd2);      // BNE, skip PC14
        imem[14] = RI(4'd4,2'd0,2'd3,8'hff);     // skipped
        imem[15] = RI(4'd4,2'd0,2'd3,8'd1);      // R3 = 1
        imem[16] = RI(4'd1,2'd1,2'd2,8'd2);      // BEQ not taken
        imem[17] = RI(4'd4,2'd0,2'd3,8'd2);      // R3 = 3
        imem[18] = RI(4'd9,2'd0,2'd0,8'h15);     // JMP to 21
        imem[19] = RI(4'd4,2'd0,2'd3,8'h55);     // skipped
        imem[20] = RI(4'd4,2'd0,2'd3,8'h66);     // skipped
        imem[21] = RI(4'd10,2'd0,2'd0,8'h1A);    // JAL to 26, link R3
        imem[22] = RI(4'd4,2'd0,2'd3,8'h11);     // skipped
        imem[23] = RI(4'd4,2'd0,2'd3,8'h22);     // skipped
        imem[24] = RI(4'd4,2'd0,2'd3,8'h33);     // skipped
        imem[25] = RI(4'd4,2'd0,2'd3,8'h44);     // skipped
        imem[26] = RR(2'd0,2'd0,2'd0,6'd28);     // WWD R0
        imem[27] = RI(4'd4,2'd0,2'd3,8'd7);      // R3 = 7
        imem[28] = RR(2'd3,2'd0,2'd3,6'd5);      // R3 = -R3 (TCP)
        imem[29] = RR(2'd3,2'd0,2'd0,6'd7);      // R0 = arithmetic R3 >> 1
        imem[30] = RI(4'd2,2'd1,2'd0,8'd2);      // BGZ R1, taken
        imem[31] = RI(4'd4,2'd0,2'd3,8'h55);     // skipped
        imem[32] = RI(4'd3,2'd3,2'd0,8'd2);      // BLZ R3, taken
        imem[33] = RI(4'd4,2'd0,2'd3,8'h66);     // skipped
        imem[34] = RI(4'd6,2'd0,2'd2,8'h00);     // R2 = 0
        imem[35] = RI(4'd5,2'd2,2'd2,8'd38);     // R2 = 38
        imem[36] = RR(2'd2,2'd0,2'd0,6'd25);     // JPR R2
        imem[37] = RI(4'd4,2'd0,2'd3,8'h77);     // skipped
        imem[38] = RI(4'd6,2'd0,2'd2,8'h00);     // R2 = 0
        imem[39] = RI(4'd5,2'd2,2'd2,8'd44);     // R2 = 44
        imem[40] = RR(2'd2,2'd0,2'd3,6'd26);     // JRL R2, link R3 = 41
        imem[41] = RI(4'd4,2'd0,2'd0,8'h11);     // skipped
        imem[42] = RI(4'd4,2'd0,2'd0,8'h22);     // skipped
        imem[43] = RI(4'd4,2'd0,2'd0,8'h33);     // skipped
        imem[44] = RR(2'd3,2'd0,2'd0,6'd28);     // WWD R3 (should be 41)
        imem[45] = RI(4'd6,2'd0,2'd2,8'h00);     // R2 = 0
        imem[46] = RI(4'd5,2'd2,2'd2,8'd50);     // R2 = 50
        imem[47] = RI(4'd10,2'd0,2'd0,8'h32);    // JAL to 50, link R3 = 48
        imem[48] = RI(4'd4,2'd0,2'd0,8'h44);     // skipped
        imem[49] = RI(4'd4,2'd0,2'd0,8'h55);     // skipped
        imem[50] = RR(2'd3,2'd0,2'd0,6'd28);     // WWD R3 (should be 48)
        imem[51] = RI(4'd4,2'd0,2'd1,8'd1);      // R1 = 1
        imem[52] = RR(2'd0,2'd0,2'd0,6'd30);     // ENI
        imem[53] = RR(2'd0,2'd0,2'd0,6'd31);     // DSI
        imem[54] = RR(2'd1,2'd0,2'd0,6'd28);     // WWD R1 (should be 1)
        imem[55] = RR(2'd0,2'd0,2'd0,6'd29);     // HLT
        repeat(3) @(negedge clk);
        reset_n=1;
        repeat(600) @(negedge clk);
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
