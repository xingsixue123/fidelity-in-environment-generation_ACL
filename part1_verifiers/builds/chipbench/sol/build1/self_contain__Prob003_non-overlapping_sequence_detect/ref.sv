module RefModule (input clk, input rst_n, input data, output reg match, output reg not_match);

reg [2:0] pos;
reg  good;

always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin pos<=0;good<=1;match<=0;not_match<=0;end
 else begin
  match<=0;not_match<=0;
  if(pos==5) begin
   match<=good&&(data==0);
   not_match<=!(good&&(data==0));
   pos<=0;good<=1;
  end else begin
   pos<=pos+1;
   case(pos)
   0:good<=good&&(data==0);
   1,2,3:good<=good&&(data==1);
   4:good<=good&&(data==0);
   endcase
  end
 end
end
endmodule
