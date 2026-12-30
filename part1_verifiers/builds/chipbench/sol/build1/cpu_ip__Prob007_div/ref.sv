module RefModule (input clk, input rst, input signed_div_i, input start_i, input annul_i, input [31:0] opdata1_i, input [31:0] opdata2_i, output reg [63:0] result_o, output reg ready_o);



reg [5:0] age;
reg  active;
reg  dz;
reg [31:0] a,b;
reg  signed_mode;
reg [31:0] amag,bmag;
reg  qneg,rneg;
reg [31:0] q,r;
always @(posedge clk) begin
 if(rst) begin result_o<=0;ready_o<=0;age<=0;active<=0;dz<=0;a<=0;b<=0;signed_mode<=0;qneg<=0;rneg<=0;end
 else if(ready_o) begin if(!start_i) begin result_o<=0;ready_o<=0;active<=0;end end
 else if(annul_i) begin result_o<=0;ready_o<=0;age<=0;active<=0;end
 else if(!active) begin
  if(start_i) begin active<=1;age<=0;dz<=opdata2_i==0;a<=opdata1_i;b<=opdata2_i;signed_mode<=signed_div_i;end
 end else if((dz && age==1)||(!dz && age==33)) begin
  active<=0;
  if(start_i) begin
   ready_o<=1;
   if(dz) result_o<=0;
   else begin
    amag=signed_mode&&a[31]?-a:a;
    bmag=signed_mode&&b[31]?-b:b;
    q=amag/bmag; r=amag%bmag;
    if(qneg) q=-q;
    if(rneg) r=-r;
    result_o<={r,q};
   end
  end
 end else begin
  age<=age+1;
  if(!dz&&age==32) begin
   qneg<=signed_div_i&&(opdata1_i[31]^opdata2_i[31]);
   rneg<=signed_div_i&&opdata1_i[31];
  end
 end
end
endmodule
