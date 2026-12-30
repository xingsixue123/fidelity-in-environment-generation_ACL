// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match
);
reg [7:0] hist;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin hist<=0; match<=0; end
 else begin hist<={hist[6:0],a}; match<=(hist==8'b01110001); end
endmodule
