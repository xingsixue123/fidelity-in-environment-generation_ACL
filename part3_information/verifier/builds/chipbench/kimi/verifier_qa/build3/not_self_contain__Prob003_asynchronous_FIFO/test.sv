`timescale 1ns/1ps
module tb;
    reg wclk=0,rclk=0,wrstn=0,rrstn=0,winc=0,rinc=0;reg[7:0]wdata=0;
    wire rwf,rre,dwf,dre;wire[7:0]rrd,drd;
    integer errors=0,samples=0,i;
    always #5 wclk=~wclk;
    always #7 rclk=~rclk;
    RefModule r(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwf),.rempty(rre),.rdata(rrd));
    TopModule d(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(dwf),.rempty(dre),.rdata(drd));
    always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk or negedge wrstn or negedge rrstn)begin
        #0.2;samples=samples+1;if({rwf,rre,rrd}!==({rwf,rre,rrd}^{dwf,dre,drd}^{rwf,rre,rrd}))errors=errors+1;
    end
    initial begin
        #3;wrstn=0;rrstn=0;#12;wrstn=1;rrstn=1;
        repeat(25)begin @(negedge wclk);winc=1;rinc=0;wdata=$urandom;end
        repeat(30)begin @(negedge wclk);winc=0;rinc=1;end
        for(i=0;i<4000;i=i+1)begin
            @(negedge wclk);wdata=$urandom;winc=$urandom;rinc=$urandom;
            if(i%113<25)begin winc=1;rinc=0;end
            if(i%113>60&&i%113<90)begin winc=0;rinc=1;end
        end
        @(negedge wclk);wrstn=0;rrstn=0;#2;@(negedge wclk);wrstn=1;rrstn=1;
        repeat(300)begin @(negedge wclk);wdata=$urandom;winc=$urandom;rinc=$urandom;end
        #2 $finish;
    end
    initial begin #120000;$display("TIMEOUT");$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
