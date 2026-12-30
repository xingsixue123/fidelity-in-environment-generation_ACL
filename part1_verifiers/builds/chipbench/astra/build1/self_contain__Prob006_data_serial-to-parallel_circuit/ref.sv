// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire valid_a,
    input wire data_a,
    output logic ready_a,
    output logic valid_b,
    output logic [6-1:0] data_b
);
reg [5:0] wordbuf;
integer count;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin ready_a<=0; valid_b<=0; data_b<=0; count<=0; wordbuf<=0; end
 else begin
  ready_a<=1; valid_b<=0;
  if(valid_a && ready_a) begin
   wordbuf[count]<=data_a;
   if(count==5) begin data_b<={data_a,wordbuf[4:0]}; valid_b<=1; count<=0; end
   else count<=count+1;
  end
 end
end
endmodule
