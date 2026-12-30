// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst,
    input wire d1,
    input wire d2,
    input wire sel,
    output logic out1,
    output logic out2,
    output logic out3);
integer amount;
wire paid=sel ? amount>=5 : amount>=3;
always @* begin
 out1=rst && !sel && paid; out2=rst && sel && paid;
 out3=rst && (sel ? amount>5 : amount>3);
end
always @(posedge clk or negedge rst)
 if(!rst) amount<=0;
 else if(paid) amount<=0;
 else if(d1) amount<=amount+1;
 else if(d2) amount<=amount+2;
endmodule
