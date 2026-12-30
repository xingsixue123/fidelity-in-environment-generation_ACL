module RefModule(input clk,rst,signed_div_i,input[31:0]opdata1_i,opdata2_i,input start_i,annul_i,output reg[63:0]result_o,output reg ready_o);
reg[1:0]state;reg[5:0]count;reg[31:0]dividend,divisor,quotient;reg[32:0]remainder;
reg dividend_negative,divisor_negative;
wire[31:0]signed_quotient=(signed_div_i&&(opdata1_i[31]^opdata2_i[31]))?-quotient:quotient;
wire[31:0]signed_remainder=(signed_div_i&&opdata1_i[31])?-remainder[31:0]:remainder[31:0];
always @(posedge clk)begin
 if(rst)begin state<=0;count<=0;result_o<=0;ready_o<=0;dividend<=0;divisor<=0;quotient<=0;remainder<=0;dividend_negative<=0;divisor_negative<=0;end
 else case(state)
 0:begin ready_o<=0;result_o<=0;if(start_i)begin dividend_negative<=signed_div_i&&opdata1_i[31];divisor_negative<=signed_div_i&&opdata2_i[31];
   dividend<=(signed_div_i&&opdata1_i[31])?-opdata1_i:opdata1_i;divisor<=(signed_div_i&&opdata2_i[31])?-opdata2_i:opdata2_i;
   quotient<=0;remainder<=0;count<=0;state<=(opdata2_i==0)?3:1;end end
 1:if(annul_i)begin state<=0;ready_o<=0;result_o<=0;end else if(count==32)begin
   if(start_i)begin result_o<={signed_remainder,signed_quotient};ready_o<=1;state<=2;end else begin result_o<=0;ready_o<=0;state<=0;end
  end else begin
   if({remainder[31:0],dividend[31]}>={1'b0,divisor})begin remainder<={remainder[31:0],dividend[31]}-{1'b0,divisor};quotient<={quotient[30:0],1'b1};end
   else begin remainder<={remainder[31:0],dividend[31]};quotient<={quotient[30:0],1'b0};end
   dividend<={dividend[30:0],1'b0};count<=count+1;
  end
 2:begin if(start_i)begin ready_o<=1;end else begin ready_o<=0;result_o<=0;state<=0;end end
 3:begin count<=count+1;if(count==1)begin if(start_i)begin result_o<=0;ready_o<=1;state<=2;end else begin result_o<=0;ready_o<=0;state<=0;end end end
 endcase
end endmodule
