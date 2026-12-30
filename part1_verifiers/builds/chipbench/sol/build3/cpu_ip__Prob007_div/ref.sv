module RefModule(clk,rst,signed_div_i,opdata1_i,opdata2_i,start_i,annul_i,result_o,ready_o);
input wire clk;
input wire rst;
input wire signed_div_i;
input wire [31:0] opdata1_i;
input wire [31:0] opdata2_i;
input wire start_i;
input wire annul_i;
output reg [63:0] result_o;
output reg ready_o;
reg busy;reg [5:0] count;reg [31:0] a,b;reg zero;reg [31:0] q,r;reg sq,sr;always @(posedge clk) begin if(rst||annul_i)begin result_o<=0;ready_o<=0;busy<=0;count<=0;end else if(ready_o)begin if(!start_i)begin ready_o<=0;result_o<=0;busy<=0;end end else if(!busy)begin if(start_i)begin a<=signed_div_i&&opdata1_i[31]?-opdata1_i:opdata1_i;b<=signed_div_i&&opdata2_i[31]?-opdata2_i:opdata2_i;zero<=opdata2_i==0;busy<=1;count<=0;end end else begin count<=count+1'b1;if(count==32)begin sq<=signed_div_i&&(opdata1_i[31]^opdata2_i[31]);sr<=signed_div_i&&opdata1_i[31];end if((zero&&count==1)||(!zero&&count==33))begin busy<=0;if(start_i)begin ready_o<=1;if(zero)result_o<=0;else begin q=a/b;r=a%b;result_o<={sr?-r:r,sq?-q:q};end end end end end
endmodule
