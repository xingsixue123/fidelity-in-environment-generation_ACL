module tb;
    logic clk=0,rst_n=0,winc=0,rinc=0;logic [7:0] wdata=0;wire rwf,rre,dwf,dre;wire [7:0] rr,dr;integer errors=0,samples=0,i;
    always #5 clk=~clk;RefModule r(.*,.wfull(rwf),.rempty(rre),.rdata(rr));TopModule d(.*,.wfull(dwf),.rempty(dre),.rdata(dr));
    initial begin
        repeat(2)@(posedge clk);@(negedge clk);rst_n=1;
        for(i=0;i<3000;i=i+1)begin
            winc=$urandom;rinc=$urandom;wdata=$urandom;if(i%509==0)rst_n=0;else rst_n=1;
            @(posedge clk);#1;samples=samples+1;if({rwf,rre,rr}!=={dwf,dre,dr})errors=errors+1;@(negedge clk);
        end
    end
    initial begin wait(samples >= 3000); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
