// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [8-1:0] a,
    input wire [8-1:0] b,
    input wire [8-1:0] c,
    output logic [8-1:0] d
);
reg [7:0] stage;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin stage<=0; d<=0; end
 else begin stage <= (a<b ? (a<c?a:c) : (b<c?b:c)); d<=stage; end
end
endmodule
