`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg [1:0] aop; reg [2:0] f3; reg [6:0] f7; wire [3:0] rr,dd;
    integer errors=0,samples=0,a,b,c;
    RefModule r(.ALUOp(aop),.Funct7(f7),.Funct3(f3),.Operation(rr));
    TopModule d(.ALUOp(aop),.Funct7(f7),.Funct3(f3),.Operation(dd));
    task chk; begin samples=samples+1; if(rr !== (rr ^ dd ^ rr)) begin if(errors==0) $display("First mismatch at %0t aop=%b f3=%b f7=%b ref=%h dut=%h",$time,aop,f3,f7,rr,dd); errors=errors+1; end end endtask
    initial begin
        aop=0;f3=0;f7=0; @(negedge clk);
        for(a=0;a<4;a=a+1) for(b=0;b<8;b=b+1) begin
            aop=a; f3=b;
            f7=0; #1; chk; @(negedge clk);
            f7=7'b0100000; #1; chk; @(negedge clk);
            f7=7'b0000001; #1; chk; @(negedge clk);
        end
        for(c=0;c<400;c=c+1) begin aop=$urandom; f3=$urandom; f7=$urandom; #1; chk; @(negedge clk); end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
