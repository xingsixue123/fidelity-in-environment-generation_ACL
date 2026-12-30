module RefModule (
    input wire clk,
    input wire rst_n,
    input wire valid_a,
    input wire data_a,
    output logic ready_a,
    output logic valid_b,
    output logic [5:0] data_b
);
reg [5:0] word_bits;
integer count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin ready_a<=0;valid_b<=0;data_b<=0;word_bits<=0;count<=0;end
 else begin
  ready_a<=1;valid_b<=0;
  if(ready_a && valid_a) begin
   word_bits[count]<=data_a;
   if(count==5) begin data_b<={data_a,word_bits[4:0]};valid_b<=1;count<=0;end
   else count<=count+1;
  end
 end
endmodule
