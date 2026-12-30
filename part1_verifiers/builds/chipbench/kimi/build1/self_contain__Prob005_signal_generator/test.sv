module tb;
    logic clk=0,rst_n=0;logic [1:0] wave_choice=0;wire [4:0] r,d;integer errors=0,samples=0,i;
    always #5 clk=~clk;RefModule x(.*,.wave(r));TopModule y(.*,.wave(d));
    initial begin
        repeat(2)@(posedge clk);@(negedge clk);rst_n=1;
        for(i=0;i<1500;i=i+1)begin
            case((i/70)%3) 0:wave_choice=0;1:wave_choice=1;default:wave_choice=2;endcase
            if(i%499==0)rst_n=0;else rst_n=1;@(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;@(negedge clk);
        end
    end
    initial begin wait(samples >= 1500); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
