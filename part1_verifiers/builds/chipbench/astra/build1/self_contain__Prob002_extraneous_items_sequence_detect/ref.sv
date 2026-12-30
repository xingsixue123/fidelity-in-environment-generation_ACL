// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match
);
reg [8:0] hist;
reg front,back;
assign match=front & back;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin hist<=0; front<=0; back<=0; end
 else begin hist<={hist[7:0],a}; front<=hist[8:6]==3'b011; back<=hist[2:0]==3'b110; end
endmodule
