`timescale 1ns/1ps
module tb;
    reg clk=0,rst_n=0,winc=0,rinc=0;reg[7:0]wdata=0;
    wire rwf,rre,dwf,dre;wire[7:0]rrd,drd;
    wire swf,sre,twf,tre;wire[7:0]srd,trd;
    wire lwf,lre,xwf,xre;wire[7:0]lrd,xrd;
    integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwf),.rempty(rre),.rdata(rrd));
    TopModule d(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(dwf),.rempty(dre),.rdata(drd));
    RefModule #(.WIDTH(8),.DEPTH(4)) rs(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(swf),.rempty(sre),.rdata(srd));
    TopModule #(.WIDTH(8),.DEPTH(4)) ds(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(twf),.rempty(tre),.rdata(trd));
    RefModule #(.WIDTH(8),.DEPTH(32)) rl(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(lwf),.rempty(lre),.rdata(lrd));
    TopModule #(.WIDTH(8),.DEPTH(32)) dl(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(xwf),.rempty(xre),.rdata(xrd));
    task check_one(input[9:0]rv,input[9:0]dv);
        begin if(rv!==(rv^dv^rv))errors=errors+1;end
    endtask
    always @(posedge clk or negedge clk or negedge rst_n)begin
        #1;samples=samples+1;
        check_one({rwf,rre,rrd},{dwf,dre,drd});check_one({swf,sre,srd},{twf,tre,trd});check_one({lwf,lre,lrd},{xwf,xre,xrd});
    end
    initial begin
        #7 rst_n=1;
        repeat(45)begin @(negedge clk);winc=1;rinc=0;wdata=$urandom;end
        repeat(12)begin @(negedge clk);winc=1;rinc=1;wdata=$urandom;end
        repeat(55)begin @(negedge clk);winc=0;rinc=1;end
        repeat(12)begin @(negedge clk);winc=1;rinc=1;wdata=$urandom;end
        for(i=0;i<4000;i=i+1)begin
            @(negedge clk);wdata=$urandom;winc=$urandom;rinc=$urandom;
            if(i%101<20)begin winc=1;rinc=0;end
            if(i%101>=50&&i%101<70)begin winc=0;rinc=1;end
        end
        @(negedge clk);rst_n=0;#2;@(negedge clk);rst_n=1;
        repeat(100)begin @(negedge clk);winc=$urandom;rinc=$urandom;wdata=$urandom;end
        #2 $finish;
    end
    initial begin #100000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
