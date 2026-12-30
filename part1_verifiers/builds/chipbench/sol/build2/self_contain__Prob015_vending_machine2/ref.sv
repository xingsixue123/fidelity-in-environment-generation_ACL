module RefModule(input clk, input rst, input d1, input d2, input sel, output logic out1, output logic out2, output logic out3);
reg [3:0] amount;wire [3:0] price=sel?5:3;always @(posedge clk or negedge rst) if(!rst) amount<=0;else if(amount>=price) amount<=0;else if(d1) amount<=amount+1'b1;else if(d2) amount<=amount+2'd2;always @* begin out1=rst&&!sel&&amount>=3;out2=rst&&sel&&amount>=5;out3=rst&&amount>price;end
endmodule
