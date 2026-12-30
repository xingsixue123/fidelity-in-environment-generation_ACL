// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    output logic [4-1:0] gray_out
);
reg [3:0] binary; reg phase;
assign gray_out=binary^(binary>>1);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin binary<=0; phase<=0; end
 else begin phase<=!phase; if(phase) binary<=binary+1'b1; end
endmodule
