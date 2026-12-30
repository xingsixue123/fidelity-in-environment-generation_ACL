// Reference model: overlapping "1011" detector, Moore machine with registered output.
// Timing: the clock edge that samples the last bit of 1011 puts the machine in the accept state (acc);
// flag is a further register stage: it is high for exactly one cycle after the NEXT clock edge.
// Reset 'rst' is active low (modelled asynchronous; the testbench does not distinguish sync/async).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    reg [2:0] hist;   // the last three data bits seen since reset (zero filled, can never fake a match)
    reg       acc;    // accept state: the last four bits sampled were 1011

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            hist <= 3'b000;
            acc  <= 1'b0;
            flag <= 1'b0;
        end else begin
            hist <= {hist[1:0], data};
            acc  <= ({hist, data} == 4'b1011);
            flag <= acc;
        end
    end
endmodule
