// Reference CP0 register block (OpenMIPS-style, all registers updated at posedge clk).
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    // exception handling helper: EXL, ExcCode, and (conditionally) BD / EPC
    task automatic take_exc(input [4:0] code, input bit always_epc);
        begin
            status_o[1] <= 1'b1;
            cause_o[6:2] <= code;
            if (always_epc || status_o[1] == 1'b0) begin
                cause_o[31] <= is_in_delayslot_i;
                epc_o <= is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;
            end
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h1000_0000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h0000_8000;
            prid_o      <= 32'h004C_0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o) timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    R_STATUS:  status_o <= data_i;
                    R_CAUSE:   begin cause_o[9:8] <= data_i[9:8]; cause_o[23:22] <= data_i[23:22]; end
                    R_EPC:     epc_o <= data_i;
                    default: ;
                endcase
            end
            case (excepttype_i)
                32'h0000_0001: take_exc(5'd0,  1'b1);   // interrupt: EPC/BD always updated
                32'h0000_0008: take_exc(5'd8,  1'b0);   // syscall
                32'h0000_000a: take_exc(5'd10, 1'b0);   // invalid instruction
                32'h0000_000c: take_exc(5'd12, 1'b0);   // overflow
                32'h0000_000d: take_exc(5'd13, 1'b0);   // trap
                32'h0000_000e: status_o[1] <= 1'b0;     // ERET
                default: ;
            endcase
        end
    end

    always @(*) begin
        data_o = 32'd0;
        if (!rst) begin
            case (raddr_i)
                R_COUNT:   data_o = count_o;
                R_COMPARE: data_o = compare_o;
                R_STATUS:  data_o = status_o;
                R_CAUSE:   data_o = cause_o;
                R_EPC:     data_o = epc_o;
                R_PRID:    data_o = prid_o;
                R_CONFIG:  data_o = config_o;
                default:   data_o = 32'd0;
            endcase
        end
    end
endmodule
