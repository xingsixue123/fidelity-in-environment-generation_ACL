// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire valid_a,
  input wire data_a,
  output logic ready_a,
  output logic valid_b,
  output logic [5:0] data_b
);
integer count;reg [5:0] bits;
always @(posedge clk or negedge rst_n) if(!rst_n) begin ready_a<=0;valid_b<=0;data_b<=0;bits<=0;count<=0;end
else begin ready_a<=1;valid_b<=0;
 if(valid_a && ready_a) begin
 bits[count]<=data_a;
 if(count==5) begin count<=0;data_b<={data_a,bits[4:0]};valid_b<=1;end else count<=count+1;
 end
end
endmodule
