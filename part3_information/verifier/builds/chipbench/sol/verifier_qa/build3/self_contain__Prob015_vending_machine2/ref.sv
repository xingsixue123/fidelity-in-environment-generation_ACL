module RefModule (input wire clk, input wire rst, input wire d1, input wire d2, input wire sel, output logic out1, output logic out2, output logic out3);
integer amount; always @(posedge clk or negedge rst) if(!rst) amount<=0; else if(amount >= (sel?5:3)) amount<=0; else if(d1) amount<=amount+1; else if(d2) amount<=amount+2; always @* begin out1=rst && !sel && amount>=3; out2=rst && sel && amount>=5; out3=rst && (sel ? amount>5:amount>3); end
endmodule
