`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [7:0] data_in,
    input wire valid_a,
    input wire ready_b,
    output logic ready_a,
    output logic valid_b,
    output logic [9:0] data_out
);

integer count;
assign ready_a=!(valid_b && !ready_b);
always @(posedge clk or negedge rst_n)begin
 if(!rst_n)begin count<=0;valid_b<=0;data_out<=0;end
 else begin
  if(valid_b && ready_b)valid_b<=0;
  if(valid_a && ready_a)begin
   data_out<=(count==0?10'd0:data_out)+{2'b0,data_in};
   if(count==3)begin valid_b<=1;count<=0;end else count<=count+1;
  end
 end
end
endmodule
