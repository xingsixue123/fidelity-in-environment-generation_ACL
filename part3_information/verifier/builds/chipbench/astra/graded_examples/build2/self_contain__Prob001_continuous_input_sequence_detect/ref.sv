// Behavioral oracle; only externally specified behavior is modeled.
module RefModule #(parameter REF_LEGACY_MATCH_RESET=0)(
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match);
reg [7:0] history;
always @(posedge clk or negedge rst_n)if(!rst_n)history<=0;else history<={history[6:0],a};
generate if(REF_LEGACY_MATCH_RESET)begin
always @(posedge clk or posedge rst_n)if(!rst_n)match<=0;else match<=(history==8'h71);
end else begin
always @(posedge clk or negedge rst_n)if(!rst_n)match<=0;else match<=(history==8'h71);
end endgenerate
endmodule
