module tb;
    logic clk=0,rst_n=0,valid_a=0,ready_b=0;logic [7:0] data_in=0;wire rra,rvb,dra,dvb;wire [9:0] rd,dd;integer errors=0,samples=0,i;
    always #5 clk=~clk;RefModule r(.*,.ready_a(rra),.valid_b(rvb),.data_out(rd));TopModule d(.*,.ready_a(dra),.valid_b(dvb),.data_out(dd));
    initial begin
        for(i=0;i<3000;i=i+1)begin @(negedge clk);valid_a=$urandom;ready_b=$urandom;data_in=$urandom;if(i%401==0)rst_n=0;else rst_n=1;
            #1;samples=samples+1;if({rra,rvb,rd}!=={dra,dvb,dd})errors=errors+1;
            @(posedge clk);#1;samples=samples+1;if({rra,rvb,rd}!=={dra,dvb,dd})errors=errors+1;
        end
    end
    initial begin wait(samples >= 6000); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
