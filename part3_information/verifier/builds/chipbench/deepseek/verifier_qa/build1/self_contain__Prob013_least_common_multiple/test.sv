`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, vld_in; reg [7:0] A,B; wire [15:0] lr,ld; wire [7:0] mr,md; wire vr,vd;
    integer errors=0,samples=0,i,k,chg;
    reg [7:0] pA [0:11]; reg [7:0] pB [0:11];
    RefModule r(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lr),.mcd_out(mr),.vld_out(vr));
    TopModule d(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(ld),.mcd_out(md),.vld_out(vd));
    task chk; begin
        samples=samples+1;
        if(vr !== (vr ^ vd ^ vr)) begin if(errors==0) $display("vld mismatch at %0t ref=%b dut=%b",$time,vr,vd); errors=errors+1; end
        if(vr === 1'b1) begin
            if(lr !== (lr ^ ld ^ lr)) begin if(errors==0) $display("lcm mismatch at %0t ref=%h dut=%h",$time,lr,ld); errors=errors+1; end
            if(mr !== (mr ^ md ^ mr)) begin if(errors==0) $display("mcd mismatch at %0t ref=%h dut=%h",$time,mr,md); errors=errors+1; end
        end
    end endtask
    initial begin
        pA[0]=1;   pB[0]=1;
        pA[1]=2;   pB[1]=3;
        pA[2]=6;   pB[2]=4;
        pA[3]=12;  pB[3]=18;
        pA[4]=255; pB[4]=1;
        pA[5]=7;   pB[5]=5;
        pA[6]=16;  pB[6]=16;
        pA[7]=9;   pB[7]=6;
        pA[8]=100; pB[8]=75;
        pA[9]=3;   pB[9]=2;
        pA[10]=250;pB[10]=125;
        pA[11]=17; pB[11]=19;
        rst_n=0; vld_in=0; A=1; B=1;
        repeat(3) @(negedge clk);
        rst_n=1;
        for(k=0;k<12;k=k+1) begin
            @(negedge clk); vld_in=1; A=pA[k]; B=pB[k];
            chg=0;
            @(posedge clk); #1;
            while(vr !== 1'b1) begin
                @(posedge clk); #1;
                chg=chg+1;
                if(chg>5 && (chg%7)==0) begin A=$urandom; B=$urandom; end
            end
            @(negedge clk); vld_in=0;
            @(negedge clk);
        end
        // asynchronous reset while vld_out is high
        @(negedge clk); vld_in=1; A=8'd6; B=8'd4;
        @(posedge clk); #1;
        while (vr !== 1'b1) begin @(posedge clk); #1; end
        @(negedge clk); vld_in=0; rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<1200;i=i+1) begin
            @(negedge clk);
            vld_in=(($urandom%10)<8);
            A=$urandom_range(1,255);
            B=$urandom_range(1,255);
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1; vld_in=1; A=8; B=6;
        @(posedge clk); #1; chk;
        for(i=0;i<50;i=i+1) begin @(posedge clk); #1; chk; end
        $finish;
    end
    always @(posedge clk) #1 chk;
    initial begin #2000000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
