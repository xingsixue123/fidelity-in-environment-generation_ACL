// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire data,
    output logic match,
    output logic not_match
);
reg [5:0] hist;
integer count;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin hist<=0; count<=0; match<=0; not_match<=0; end
 else begin
  hist<={hist[4:0],data}; match<=0; not_match<=0;
  if(count==5) begin
   count<=0; match<=({hist[4:0],data}==6'b011100); not_match<=({hist[4:0],data}!=6'b011100);
  end else count<=count+1;
 end
endmodule
