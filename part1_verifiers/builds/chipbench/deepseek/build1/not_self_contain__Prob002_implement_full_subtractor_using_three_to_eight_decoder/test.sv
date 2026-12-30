`timescale 1ns/1ps
module tb;
    reg A,B,Ci; wire D_r,Co_r,D_d,Co_d;
    wire [1:0] all_r={D_r,Co_r}, all_d={D_d,Co_d};
    RefModule r(.A(A),.B(B),.Ci(Ci),.D(D_r),.Co(Co_r));
    TopModule d(.A(A),.B(B),.Ci(Ci),.D(D_d),.Co(Co_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=10) $display("MISMATCH t=%0t A=%b B=%b Ci=%b ref=%b dut=%b",$time,A,B,Ci,all_r,all_d); end end endtask
    initial begin
        for(i=0;i<8;i=i+1) begin {A,B,Ci}=i[2:0]; #1; check; end
        for(i=0;i<100;i=i+1) begin A=$urandom;B=$urandom;Ci=$urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
