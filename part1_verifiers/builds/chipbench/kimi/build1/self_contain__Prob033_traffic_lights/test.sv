module tb;
    logic clk=0,rst_n=0,pass_request=0;wire [7:0] rc,dc;wire [2:0] rl,dl;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule r(.*,.clock(rc),.red(rl[2]),.yellow(rl[1]),.green(rl[0]));TopModule d(.*,.clock(dc),.red(dl[2]),.yellow(dl[1]),.green(dl[0]));
    initial for(i=0;i<1200;i=i+1)begin @(negedge clk);pass_request=$urandom;if(i%313==0)rst_n=0;else rst_n=1;#1;samples=samples+1;if({rc,rl}!=={dc,dl})errors=errors+1;@(posedge clk);#1;samples=samples+1;if({rc,rl}!=={dc,dl})errors=errors+1;end
    initial begin wait(samples >= 2400); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
