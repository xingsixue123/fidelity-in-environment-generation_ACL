module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output logic valid_out,
    output logic [15:0] data_out
);
reg have_first;reg [7:0] first;
always @(posedge clk or negedge rst_n)
if(!rst_n) begin have_first<=0;first<=0;valid_out<=0;data_out<=0;end
else begin
valid_out<=0;
if(valid_in) begin
if(!have_first) begin first<=data_in;have_first<=1;end
else begin data_out<={first,data_in};valid_out<=1;have_first<=0;end
end
end
endmodule
