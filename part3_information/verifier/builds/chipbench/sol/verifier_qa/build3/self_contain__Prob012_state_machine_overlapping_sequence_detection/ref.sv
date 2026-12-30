module RefModule (input wire clk, input wire rst, input wire data, output logic flag);
logic [3:0] sh; logic accept; always @(posedge clk or negedge rst) if(!rst) begin sh<=0; accept<=0; flag<=0; end else begin sh<={sh[2:0],data}; accept<=({sh[2:0],data}==4'b1011); flag<=accept; end
endmodule
