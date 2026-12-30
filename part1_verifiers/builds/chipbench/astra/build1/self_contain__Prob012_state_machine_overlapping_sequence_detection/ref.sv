// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag
);
reg [3:0] hist;
reg detected;
always @(posedge clk or negedge rst) begin
 if(!rst) begin hist<=0; detected<=0; flag<=0; end
 else begin hist<={hist[2:0],data}; detected<=({hist[2:0],data}==4'b1011); flag<=detected; end
end
endmodule
