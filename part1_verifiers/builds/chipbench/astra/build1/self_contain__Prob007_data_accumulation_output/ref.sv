// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [8-1:0] data_in,
    input wire valid_a,
    input wire ready_b,
    output logic ready_a,
    output logic valid_b,
    output logic [10-1:0] data_out
);
integer count;
assign ready_a=!(valid_b && !ready_b);
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin count<=0; valid_b<=0; data_out<=0; end
 else begin
  if(ready_b) valid_b<=0;
  if(valid_a && ready_a) begin
   if(count==0) data_out<={2'b0,data_in}; else data_out<=data_out+{2'b0,data_in};
   if(count==3) begin count<=0; valid_b<=1; end
   else count<=count+1;
  end
 end
end
endmodule
