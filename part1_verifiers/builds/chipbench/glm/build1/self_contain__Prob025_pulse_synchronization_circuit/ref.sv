module RefModule(
    input  logic clk_fast,
    input  logic clk_slow,
    input  logic rst_n,
    input  logic data_in,
    output logic data_out
);
    logic fast_toggle;
    logic sync1, sync2, sync3, prev_sync2;
    always_ff @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) fast_toggle <= 0;
        else if (data_in) fast_toggle <= !fast_toggle;
    end
    always_ff @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin sync1 <= 0; sync2 <= 0; sync3 <= 0; prev_sync2 <= 0; end
        else begin
            sync1 <= fast_toggle;
            sync2 <= sync1;
            sync3 <= sync2;
            prev_sync2 <= sync2;
        end
    end
    assign data_out = sync3 ^ sync2;
endmodule
