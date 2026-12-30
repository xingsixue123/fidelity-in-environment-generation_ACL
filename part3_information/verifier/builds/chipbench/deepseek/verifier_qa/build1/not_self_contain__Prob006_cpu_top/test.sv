`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg reset_n;
    reg inputReady=1;
    wire readM_r, readM_d;
    wire [15:0] addr_r, addr_d, ni_r, ni_d, op_r, op_d;
    wire [15:0] data;
    reg [15:0] mem [0:255];
    integer errors=0,samples=0,i,k;

    RefModule r(.readM(readM_r),.address(addr_r),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(ni_r),.output_port(op_r));
    TopModule d(.readM(readM_d),.address(addr_d),.data(data),.inputReady(inputReady),.reset_n(reset_n),.clk(clk),.num_inst(ni_d),.output_port(op_d));

    wire [15:0] mem_addr = readM_r ? addr_r : addr_d;
    assign data = (readM_r || readM_d) ? mem[mem_addr[7:0]] : 16'bz;

    task chk; begin
        samples=samples+1;
        if(readM_r !== (readM_r ^ readM_d ^ readM_r)) begin if(errors==0) $display("readM mismatch at %0t ref=%b dut=%b",$time,readM_r,readM_d); errors=errors+1; end
        if(addr_r !== (addr_r ^ addr_d ^ addr_r)) begin if(errors==0) $display("address mismatch at %0t ref=%h dut=%h",$time,addr_r,addr_d); errors=errors+1; end
        if(ni_r !== (ni_r ^ ni_d ^ ni_r)) begin if(errors==0) $display("num_inst mismatch at %0t ref=%h dut=%h",$time,ni_r,ni_d); errors=errors+1; end
        if(op_r !== op_d) begin if(errors==0) $display("output_port mismatch at %0t ref=%h dut=%h",$time,op_r,op_d); errors=errors+1; end
    end endtask
    always @(posedge clk) #1 chk;

    initial begin
        for(i=0;i<256;i=i+1) mem[i]=16'd0;
        mem[0]=16'h4105;  // ADI r1,r0,5
        mem[1]=16'h4203;  // ADI r2,r0,3
        mem[2]=16'hF6C0;  // ADD r3,r1,r2
        mem[3]=16'hFC1C;  // WWD r3
        mem[4]=16'hFE41;  // SUB r1,r3,r2
        mem[5]=16'hF41C;  // WWD r1
        mem[6]=16'hFD83;  // ORR r2,r3,r1
        mem[7]=16'hF81C;  // WWD r2
        mem[8]=16'h6212;  // LHI r2,0x12
        mem[9]=16'h5A34;  // ORI r2,r2,0x34
        mem[10]=16'hF81C; // WWD r2
        mem[11]=16'h1503; // BEQ r1,r1,+3
        mem[12]=16'h43AA; // skipped
        mem[13]=16'h43BB; // skipped
        mem[14]=16'h1602; // BEQ r1,r2,+2 (not taken)
        mem[15]=16'h4307; // ADI r3,r0,7
        mem[16]=16'hFC1C; // WWD r3
        mem[17]=16'h9014; // JMP 20
        mem[18]=16'h410F; // skipped
        mem[19]=16'h4111; // skipped
        mem[20]=16'h4101; // ADI r1,r0,1
        mem[21]=16'h4501; // ADI r1,r1,1
        mem[22]=16'h4501; // ADI r1,r1,1
        mem[23]=16'hF41C; // WWD r1
        mem[24]=16'h1502; // BEQ r1,r1,+2
        mem[25]=16'h4255; // skipped
        mem[26]=16'h9014; // JMP 20
        reset_n=0;
        repeat(3) @(negedge clk);
        reset_n=1;
        repeat(60) @(posedge clk);
        @(negedge clk); inputReady=0;
        repeat(4) @(negedge clk);
        @(negedge clk); inputReady=1;
        repeat(140) @(posedge clk);
        @(negedge clk); reset_n=0; #1; chk;
        repeat(2) @(negedge clk);
        reset_n=1;
        repeat(300) @(posedge clk);
        $finish;
    end
    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
