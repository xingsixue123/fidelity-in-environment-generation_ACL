// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [7:0] data_in,
    output logic valid_out,
    output logic [15:0] data_out);
reg [7:0] previous;
reg pending;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin previous<=0; pending<=0; valid_out<=0; data_out<=0; end
 else begin
   valid_out<=0;
   if(valid_in) begin
     previous<=data_in; pending<=!pending;
     if(pending) begin data_out<={previous,data_in}; valid_out<=1; end
   end
 end
endmodule
