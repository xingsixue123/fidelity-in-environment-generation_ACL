module RefModule (
    input  logic clk_fast,
    input  logic clk_slow,
    input  logic rst_n,
    input  logic data_in,
    output logic data_out
);
    logic toggle_fast;
    logic sync1, sync2, sync3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n)
            toggle_fast <= 1'b0;
        else if (data_in)
            toggle_fast <= ~toggle_fast;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync1 <= 1'b0;
            sync2 <= 1'b0;
            sync3 <= 1'b0;
        end else begin
            sync1 <= toggle_fast;
            sync2 <= sync1;
            sync3 <= sync2;
        end
    end

    assign data_out = sync2 ^ sync3;
endmodule
