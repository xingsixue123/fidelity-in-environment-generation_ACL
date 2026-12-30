module RefModule(input clk,input rst,input d1,input d2,input sel,output logic out1,output logic out2,output logic out3);
  logic [3:0] amount;
  always @(*) begin
    out1=(sel==0 && amount>=4'd3);
    out2=(sel==1 && amount>=4'd5);
    out3=(out1 && amount>4'd3) || (out2 && amount>4'd5);
    if(!rst) begin out1=0; out2=0; out3=0; end
  end
  always @(posedge clk or negedge rst) begin
    if(!rst) amount<=0;
    else if(amount>=(sel ? 4'd5 : 4'd3)) amount<=0;
    else amount<=amount + (d1 ? 4'd1 : (d2 ? 4'd2 : 4'd0));
  end
endmodule
