// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] data_in,
    input wire valid_a,
    input wire ready_b,
    output logic ready_a,
    output logic valid_b,
    output logic [9:0] data_out);
reg [1:0] count;
assign ready_a=~valid_b | ready_b;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin count<=0; valid_b<=0; data_out<=0; end
 else if(ready_a) begin
   valid_b<=0;
   if(valid_a) begin
     data_out<=count==0 ? {2'b0,data_in} : data_out+data_in;
     count<=count+1'b1;
     valid_b<=count==3;
   end
 end
endmodule
